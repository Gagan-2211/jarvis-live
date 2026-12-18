"""Score a read-only copy of career jobs against a private CV facts file."""

import argparse
import calendar
import csv
import json
import os
import re
import shutil
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing, contextmanager
from datetime import date
from fractions import Fraction
from html import unescape
from pathlib import Path

from cv_judge import (
    ENROLMENT, LEVELS, OPTIONAL, Judgement, KeywordJudge, degree_levels,
    language_requirements, requirement_labels,
)

MUST_HEADINGS = (
    "essential skills", "mandatory skills", "required skills", "must[- ]haves?",
    "minimum qualifications", "required qualifications", "(?:your |other )?requirements",
    "(?:your )?qualifications(?: & requirements)?", "(?:your )?profile",
    "what you (?:bring|need|will need)", "what you'll need", "what we (?:expect|need)",
    "what we(?:(?: are|'re) looking for)", "who you are", "about you", "your skills",
    "education (?:&|and) experience", "dein profil", "ihr profil", "passend zum profil",
    "das bringst du mit", "was du mitbringst", "das bringen sie mit", "was sie mitbringen",
    "qualifikationen(?: & anforderungen)?", "anforderungen", "essenzielle fähigkeiten",
    "fachliche (?:anforderungen|qualifikationen)", "das wünschen wir uns",
    "grundvoraussetzungen", "profil", "fachliche fähigkeiten",
)
NICE_HEADINGS = (
    "beneficial skills", "preferred (?:qualifications|skills|requirements)",
    "(?:additional skills / )?nice[- ]to[- ]haves?", "bonus(?: points| skills)?",
    "von vorteil", "wünschenswert", "optionale kenntnisse",
)
STOP_HEADINGS = (
    "what (?:we|you'll) offer", "what we (?:provide|bring)", "what you(?:'ll| will) get",
    "about (?:us|the company|the role|your role)", "who we are", "our (?:company|mission)",
    "company (?:overview|description)", "(?:your |key )?responsibilities",
    "what you(?:(?:'ll| will) (?:do|work on)| do)", "your (?:tasks|role|impact)",
    "the role", "role overview", "what makes this role hard", "overview",
    "(?:compensation & )?benefits", "compensation", "perks", "our interview (?:plan|process)",
    "how to apply", "additional information", "equal opportunity", "note to applicants",
    "privacy & talent community", "the next chapter of robotics",
    "location", "duration", "details", "wer wir sind", "(?:was )?wir bieten",
    "unser angebot", "deine aufgaben", "ihre aufgaben", "abwechslungsreiche aufgaben",
    "aufgaben", "über uns", "deine vorteile", "das erwartet dich",
)
HEADINGS = re.compile(
    r"(?<![\w/])(?:" + "|".join(
        "(?P<" + group + ">" + "|".join(patterns) + ")"
        for group, patterns in (("must", MUST_HEADINGS), ("nice", NICE_HEADINGS), ("stop", STOP_HEADINGS))
    ) + r")(?![\w/-])", re.I
)
LANGUAGE_REQUIRED = re.compile(r"\b(?:required|mandatory|essential|must|erforderlich|vorausgesetzt)\b", re.I)
GENERIC_HEADINGS = {
    "requirements", "qualifications", "profile", "bonus", "details", "duration",
    "location", "benefits", "the role", "compensation", "overview", "aufgaben", "anforderungen",
}
BULLET = re.compile(r"\s+-\s+|\s*[•◦▪●]\s*|\n+")
ITEM_START = re.compile(
    r"(?<=\s)(?=(?:"
    r"(?:Strong|Solid|Proven|Practical|Previous|Relevant|Professional|Demonstrated|"
    r"Hands-on|Extensive|Deep|Good|Excellent|Confident|Basic|Working|Prior|First|"
    r"Advanced|Minimum|At least|Fluent|Very good|Foundational|Structured|Clear|Personal|"
    r"Proficient|Able|Comfort|Curiosity)\s+"
    r"(?:[a-z0-9]|ROS\b|English\b|German\b|Python\b|C[+#])"
    r"|(?:Experience|Familiarity|Proficiency|Knowledge|Exposure|Background|Comfortable|"
    r"Understanding|Ability|Degree|Interest|Willingness|Skilled|Currently|Enrol(?:l?ed|l?ment))\b"
    r"|Bachelor['’]s|Master['’]s|(?:[0-9]+\+|[0-9]+[–-][0-9]+) years"
    r"|(?:Eine abgeschlossene|Abgeschlossene[sn]?|Berufserfahrung|Mehrjährige|Erste|Fundierte|Ausgeprägte\w*|"
    r"Sicherer|Sichere|Fließende|Fliessende|Verhandlungssichere?\w*|Sehr gute|Gute|"
    r"Selbstständige|Selbständige|Sorgfältige|Hohes|Fähigkeit|Reisebereitschaft|"
    r"Verfügbarkeit|Du bist|Du hast|Du konntest|Du arbeitest|Erfahrung|Kenntnisse|"
    r"Umgang|Routinierter|Studium|Führerschein|Eigenmotivation|Bereitschaft|Zuverlässige|"
    r"Im Zusammenhang|Dich zeichnet|Du stehst)\b"
    r"))"
)
LABEL = re.compile(
    r"^(?:[A-ZÄÖÜ][\w+/#&.-]*)(?:[ \t]+[\w+/#&.-]+){0,5}\s*:\s+"
)
SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9“"])')
EXAMPLE = re.compile(r"\b(?:e\.\s*g|i\.\s*e|z\.\s*b|bzw|etc|min|max|ca|al)\.$", re.I)
SUBHEAD = re.compile(
    r"\b(?:EDUCATION(?: AND EXPERIENCE)?|SKILLS(?: & INTERESTS)?|SOFT SKILLS|"
    r"(?:Technical |Professional |Product |Soft )Skills|Academic Excellence)\s*:?\s*"
    r"|^(?:Skills|Education(?: and Experience)?|Experience|Language(?: Skills)?|Languages)$"
)
INLINE_LABEL = re.compile(
    r"(?<=\s)(?=[A-ZÄÖÜ][\w+/#&.-]*(?:\s+(?:[A-ZÄÖÜ][\w+/#&.-]*|&)){0,4}:\s+)"
)
OPTIONAL_DETAIL = re.compile(
    r"\(([^()]*)\)|([,;]\s*(?:ideally|preferably|vorzugsweise|idealerweise)\s+[^;]+)",
    re.I,
)

INTERNSHIP = re.compile(r"\b(?:interns?|internships?|Praktikum|Praktikant(?:in|en|innen)?|Praktika)\b", re.I)
WORKING_STUDENT = re.compile(r"\b(?:working[ -]student|Werkstudent(?:in|en|innen)?)\b", re.I)
THESIS = re.compile(
    r"\b(?:(?:Master|Bachelor)?[- ]?thesis|(?:Master|Bachelor|Abschluss)arbeit(?:en)?)\b", re.I
)
ASSISTANT = re.compile(
    r"\b(?:student[ -]assistant|Hiwi(?:s)?|studentische Hilfskraft|wissenschaftliche Hilfskraft)\b", re.I
)
GERMAN_LOCATION = re.compile(
    r"\b(?:Germany|Deutschland|Berlin|Hamburg|München|Muenchen|Munich|Stuttgart|Frankfurt"
    r"|Mainz|Wiesbaden|Köln|Koeln|Cologne|Düsseldorf|Duesseldorf|Dresden|Leipzig|"
    r"Bonn|Bremen|Hannover|Hanover|Heidelberg|Karlsruhe|Darmstadt|Mannheim|Aachen|"
    r"Nürnberg|Nuernberg|Nuremberg|Augsburg|Ingolstadt|Ulm|Erlangen|Regensburg|"
    r"Fürstenfeldbruck|Fuerstenfeldbruck|Kaufbeuren|Gemmingen|Tübingen|Tuebingen|"
    r"Göttingen|Goettingen|Freiburg|Jena|Potsdam|Saarbrücken|Essen|Dortmund|Kiel|"
    r"Wolfsburg|Braunschweig|Rostock|Konstanz|Bochum|Bielefeld|Münster|Muenster|"
    r"Bavaria|Bayern|Baden-Württemberg|Baden-Wuerttemberg)\b", re.I
)
FOREIGN_LOCATION = re.compile(
    r"\b(?:(?-i:US|USA|UK|U\.S\.|U\.K\.)(?=\W|$)|Switzerland|Schweiz|Zürich|Zurich"
    r"|St\.? Gallen|Bern|Basel|Geneva|Genf|United Kingdom|Great Britain|England|London"
    r"|United States|Boston|San Francisco|California|Massachusetts|New York|Seattle|Chicago"
    r"|Toronto|Canada|Istanbul|Turkey|Türkiye|Austria|Österreich|Vienna|Wien|France|Paris"
    r"|Netherlands|Amsterdam|Poland|Warsaw|Spain|Madrid|Barcelona|Italy|Milan|Sweden"
    r"|Stockholm|Denmark|Copenhagen|Norway|Oslo|Belgium|Brussels|Portugal|Lisbon"
    r"|China|Japan|India|Singapore|Australia)\b|(?<!\w)(?:U\.S\.|U\.K\.)(?!\w)", re.I
)
GERMAN_WORD = re.compile(
    r"\b(?:und|oder|mit|für|wir|unser\w*|dein\w*|du|einem|eine|einer|eines|"
    r"sowie|bringst|hast|wirst|dich|bei|deutschkenntnisse|erfahrung|kenntnisse|"
    r"aufgaben|förderung|wünschenswert|gesucht|immatrikuliert)\b", re.I
)
MONTH_NAMES = {
    "january": 1, "jan": 1, "januar": 1, "jänner": 1, "february": 2, "feb": 2, "februar": 2,
    "march": 3, "mar": 3, "märz": 3, "maerz": 3, "mär": 3, "april": 4, "apr": 4,
    "may": 5, "mai": 5, "june": 6, "jun": 6, "juni": 6, "july": 7, "jul": 7, "juli": 7,
    "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10,
    "oct": 10, "oktober": 10, "okt": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12, "dezember": 12, "dez": 12,
}
MONTH = r"(?:" + "|".join(MONTH_NAMES) + r")"
START_VALUE = (
    r"(?P<when>\d{4}-(?:0[1-9]|1[0-2])(?:-[0-3]\d)?\b|"
    r"[0-3]?\d\.\s*(?:0?[1-9]|1[0-2])\.\s*\d{4}\b|"
    r"(?:\d{1,2}\.?(?:st|nd|rd|th)?\s+)?"
    + MONTH + r"\b\.?(?:\s+\d{1,2}(?:st|nd|rd|th)?\b)?(?:,?\s+\d{4}\b)?)"
)
START = re.compile(
    r"\b(?:start(?:ing)?(?:[- ](?:date|time|month))?|beginn(?:t|en)?|starttermin|eintritt(?:stermin)?"
    r"|begins?|commenc(?:e|es|ement|ing)|ab)\s*[:=]?\s*"
    r"(?:(?:in|on|from|as of|ist|im|am|ab|zum?|the|early|mid|late|Anfang|Mitte|Ende)\s*[- ]?)*"
    + START_VALUE, re.I,
)
START_AFTER_DATE = re.compile(r"\b" + START_VALUE + r"\s+start(?: date)?\b", re.I)
IMMEDIATE_START = re.compile(
    r"\b(?:immediately|immediate start|ab sofort|zum nächstmöglichen zeitpunkt|ASAP)\b", re.I
)
NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "ein": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6,
    "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12,
}
NUMBER = r"(?:\d+|" + "|".join(NUMBERS) + r")"
MONTH_COUNT = (
    r"(?P<count>" + NUMBER + r")\s*(?:[-–—]\s*|\s+to\s+|\s+bis\s+)?"
    r"(?:(?:" + NUMBER + r")\s*[- ]?)?(?:months?|Monat(?:e[nr]?)?)\b"
)
DURATION = re.compile(
    r"\b(?:duration|length|Dauer|Laufzeit|Mindestdauer|Zeitraum|"
    r"(?:internship|placement|Praktikum)\s+(?:will last|lasts|dauert))\s*:?\s*"
    r"(?:(?:of|von|at least|minimum(?: of)?|mindestens|mind\.?)\s+)?"
    r"(?:(?:fixed[- ]term|typically|approx\.?|circa|etwa|ca\.?)\s+)?"
    + MONTH_COUNT + r"|\b(?:at least|minimum(?: of)?|mindestens|mind\.?|für|for)\s+"
    + MONTH_COUNT.replace("<count>", "<minimum>"), re.I
)
FIXED_DURATION = re.compile(
    r"\b" + MONTH_COUNT + r"\s+(?:(?:full[- ]time|working student)\s+)?"
    r"(?:internship|placement|Praktikum)\b", re.I
)


def _heading(text, match):
    name = match[0].lower()
    before = text[:match.start()].rstrip(" \t")
    after = text[match.end():]
    explicit = re.match(r"[ \t\xa0]*(?::|[•◦▪●]|[-–—]\s|\n)", after)
    boundary = not before or before.endswith((".", "!", "?", ":", ";", "\n", "\xa0", "•", "–", "-"))
    content = after.lstrip()
    if name == "requirements" and re.match(r"(?:engineering|definition|gathering)\b", content, re.I):
        return False
    content_start = content[:1]
    if name in GENERIC_HEADINGS:
        if explicit and (boundary or match[0][0].isupper() or name == "bonus"):
            return True
        if name == "requirements" and not match[0].isupper():
            return False
        return bool(
            (match[0].isupper() or match[0][0].isupper())
            and bool(content_start and (content_start.isupper() or content_start.isdigit()))
            and (name in {"qualifications", "requirements"} or boundary)
        )
    if name == "von vorteil" and not (boundary or explicit):
        return bool(match[0].startswith("Von") and LABEL.match(content))
    if name in {"essential skills", "beneficial skills", "preferred qualifications", "nice to have"}:
        return bool(boundary or explicit or match[0][0].isupper())
    return bool(boundary or explicit or (match[0][0].isupper()
                and content_start and (content_start.isupper() or content_start.isdigit())))


def _items(section):
    bullet_items = BULLET.split(section)
    infer = len(bullet_items) == 1 and not section.lstrip().startswith("-")
    if infer:
        bullet_items = re.split(r"\s+\xa0\s+(?=[A-ZÄÖÜ])", section)
    for bullet in bullet_items:
        bullet = bullet.strip(" \t\xa0:•◦▪●–—-\n")
        start = 0
        sentences = []
        for match in SENTENCE.finditer(bullet):
            before, after = bullet[:match.start()], bullet[match.end():]
            if (not EXAMPLE.search(before)
                and not (before.endswith(("e.", "i.", "z.")) and re.match(r"[geb]\.\s", after, re.I))
                and before.count("(") == before.count(")")
                and not re.match(r"(?:OR|ODER)\s", after)):
                sentences.append(bullet[start:match.start()])
                start = match.end()
        sentences.append(bullet[start:])
        for sentence in sentences:
            for entry in SUBHEAD.split(sentence):
                entry = entry.strip()
                if not infer or not entry:
                    yield entry
                    continue
                label = LABEL.match(entry)
                if label:
                    body, *rest = INLINE_LABEL.split(entry[label.end():])
                    yield label[0] + body
                    yield from rest
                    continue
                start = 0
                for match in ITEM_START.finditer(entry):
                    prefix = entry[start:match.start()].rstrip()
                    if not prefix or prefix.count("(") != prefix.count(")"):
                        continue
                    if re.search(
                        r"\b(?:a|an|in|of|with|or|and|und|oder|sowie|im|dem|ein|eine|"
                        r"mindestens|dreijährige|mehrjährige|erste|fundierte|sicherer|routinierter|praktische)\s*$",
                        prefix, re.I,
                    ):
                        continue
                    yield prefix
                    start = match.start()
                yield entry[start:]


def split_requirements(description):
    text = unescape(description).replace("’", "'")
    headings = [match for match in HEADINGS.finditer(text) if _heading(text, match)]
    must, nice = [], []
    for index, heading in enumerate(headings):
        if heading.lastgroup == "stop":
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        section = text[heading.end():end]
        for item in _items(section):
            item = " ".join(item.split()).strip(" :;")
            if not item or not any(char.isalnum() for char in item):
                continue
            if re.match(r"^(?:OR|ODER)\s+", item) and must and heading.lastgroup == "must":
                must[-1] += " " + item
                continue
            if heading.lastgroup == "nice":
                nice.append(item)
                continue
            # Keep required material when a separate detail in the item is optional.
            def optional_detail(match):
                detail = (match[1] or match[2]).lstrip(",; ").strip()
                if OPTIONAL.search(detail) or match[2]:
                    if requirement_labels(detail):
                        nice.append(detail)
                    return ""
                return match[0]

            item = re.sub(r"\s+([.!?])", r"\1", OPTIONAL_DETAIL.sub(optional_detail, item)).strip()
            clauses = re.split(r"\s*;\s*(?!or\b|oder\b)|,(?=\s*(?:English|German|Englisch|Deutsch)\b)", item, flags=re.I)
            for clause in clauses:
                if clause.strip():
                    (nice if OPTIONAL.search(clause) else must).append(clause.strip())
    must = list(dict.fromkeys(must))
    nice = [item for item in dict.fromkeys(nice) if item not in must]
    return must, nice


def _add_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def _start_date(value, today):
    if re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value):
        return date.fromisoformat(value if len(value) == 10 else value + "-01"), len(value) == 10
    if re.fullmatch(r"\d{1,2}\.\s*\d{1,2}\.\s*\d{4}", value):
        day, month, year = map(int, value.split("."))
        return date(year, month, day), True
    month = next(MONTH_NAMES[word] for word in re.findall(r"[^\W\d_]+", value.lower()) if word in MONTH_NAMES)
    numbers = re.findall(r"\d+", value)
    year = next((int(number) for number in numbers if len(number) == 4), None)
    if year is None:
        year = today.year + (month < today.month)
    day = next((int(number) for number in numbers if len(number) < 4), 0)
    return date(year, month, day or 1), bool(day)


def _timing(text, profile, today):
    start = ("not_stated", "No explicit start date")
    duration = ("not_stated", "No minimum duration stated")
    match = START.search(text) or START_AFTER_DATE.search(text)
    immediate = IMMEDIATE_START.search(text)
    available = date.fromisoformat(profile["available_from"]) if profile.get("available_from") else None
    months = profile.get("duration_months")
    if match or immediate:
        if available is None:
            start = ("confirm", "Start stated, but CV availability is unknown")
        else:
            try:
                requested, exact = _start_date(match["when"], today) if match else (today, True)
            except ValueError:
                start = ("confirm", "Start date could not be interpreted")
            else:
                compare = available if exact else available.replace(day=1)
                end = _add_months(available, months) if months is not None else None
                label = requested.isoformat() if exact else requested.strftime("%Y-%m")
                if requested < compare:
                    start = ("blocked", f"Start {label} is before CV availability")
                elif match and end and requested > end:
                    start = ("confirm", f"Start {label} is after the CV availability window")
                else:
                    start = ("ok", "Immediate start fits" if not match else f"Start {label} fits")

    minimums = []
    matches = list(DURATION.finditer(text)) + list(FIXED_DURATION.finditer(text))
    for match in matches:
        tail = text[match.end():]
        if re.match(r"\s+(?:of\s+|an?\s+)?(?:professional |prior |work )?(?:experience|Erfahrung)\b", tail, re.I):
            continue
        count = (match.groupdict().get("minimum") or match["count"]).lower()
        minimums.append(int(count) if count.isdigit() else NUMBERS[count])
    if minimums:
        minimum = max(minimums)
        reason = f"Minimum duration {minimum} months"
        if months is None:
            duration = ("confirm", reason + ", CV duration unknown")
        else:
            duration = ("blocked" if minimum > months else "ok", reason)
    return start, duration


def blockers(ad, profile, today, must=None, nice=None):
    text = unescape(ad.get("description") or "")
    title = ad.get("title") or ""
    if must is None or nice is None:
        must, nice = split_requirements(text)
    role_types = {name for name, pattern in (("internship", INTERNSHIP), ("working_student", WORKING_STUDENT))
                  if pattern.search(title)}
    allowed = role_types & set(profile.get("role_types", []))
    thesis = bool(THESIS.search(title))
    if thesis and "thesis" in profile.get("role_types", []):
        role = ("ok", "Accepted role type: thesis")
    elif thesis or ASSISTANT.search(title):
        role = ("confirm", "Thesis or student assistant role")
    elif allowed:
        role = ("ok", "Accepted role type: " + ", ".join(sorted(allowed)))
    else:
        role = ("blocked", "Title has no accepted role type")

    locations = ad.get("secondary_locations") or []
    if isinstance(locations, str):
        locations = [locations]
    locations = [ad.get("location") or "", *locations]
    if any(GERMAN_LOCATION.search(place) for place in locations if place):
        location = ("ok", "Location in Germany")
    elif any(FOREIGN_LOCATION.search(place) for place in locations if place):
        location = ("blocked", "Stated locations are outside Germany")
    else:
        location = ("confirm", "German work location unclear")

    enrolment = ("not_stated", "No enrolment requirement stated")
    enrolled = degree_levels(profile.get("enrolled_level", ""))
    enrolment_text = must if must else [text]
    for requirement in enrolment_text:
        alternatives = re.split(r"\s+(?:OR|ODER)\s+", requirement)
        if (not all(ENROLMENT.search(branch) for branch in alternatives)
            or OPTIONAL.search(requirement)
            or re.search(r"\b(?:or (?:recently )?graduated|oder (?:kürzlich )?abgeschlossen)\b",
                         requirement, re.I)):
            continue
        levels = degree_levels(requirement)
        if re.search(r"\b(?:or higher|oder höher)\b", requirement, re.I):
            if "bachelor" in levels:
                levels |= {"master", "phd"}
            if "master" in levels:
                levels.add("phd")
        if levels and enrolled and not levels & enrolled:
            enrolment = ("blocked", "Required enrolment: " + " or ".join(sorted(levels)))
            break
        enrolment = ("ok", "Enrolment accepts CV level" if levels else "Any student enrolment accepted")

    german = ("not_stated", "No German requirement stated")
    current = profile.get("german_level", "").upper()
    ads_language = (ad.get("posting_language") or "").lower().split("-")[0]
    # Company boilerplate can be in English even when the profile and duties are German.
    german_prose = re.split(r"\b(?:what we offer|about us)\b", text, maxsplit=1, flags=re.I)[0]
    german_words = GERMAN_WORD.findall(german_prose)
    german_ad = ads_language in {"de", "deutsch", "german"} or len(german_words) >= 3
    language_text = list(must)
    if not must and not nice:
        language_text.extend(_items(german_prose))
    else:
        # A requirement stated before the first heading can still disqualify a role.
        first_heading = next((heading for heading in HEADINGS.finditer(text) if _heading(text, heading)), None)
        intro = text[:first_heading.start()] if first_heading else ""
        language_text.extend(clause for clause in _items(intro) if LANGUAGE_REQUIRED.search(clause))
    required_levels = [
        level for requirement in language_text
        for language, level, optional in language_requirements(requirement)
        if language == "German" and level and not optional
    ]
    if required_levels:
        needed = max(required_levels, key=LEVELS.get)
        if current not in LEVELS:
            german = ("confirm", f"German {needed} required, CV level unknown")
        else:
            german = ("blocked" if LEVELS[current] < LEVELS[needed] else "ok",
                      f"German {needed} required, CV {current}")
    else:
        german_mentions = [(level, optional or from_nice)
                           for items, from_nice in ((language_text, False), (nice, True))
                           for requirement in items
                           for language, level, optional in language_requirements(requirement)
                           if language == "German"]
        if any(not level and not optional for level, optional in german_mentions):
            german = ("confirm", "German mentioned without a required level")
        elif german_ad and not any(level for level, _ in german_mentions):
            german = ("confirm", "German-language ad without a stated German level")

    start, duration = _timing(text, profile, today)
    return dict(role_type=role, location=location, enrolment=enrolment, start=start,
                duration=duration, german=german)


def validate_judgements(requirements, judgements, lines):
    if len(judgements) != len(requirements):
        raise ValueError("Judge must return one verdict for each requirement")
    valid_ids = {line["id"] for line in lines}
    checked = []
    for requirement, judgement in zip(requirements, judgements):
        if judgement.verdict not in ("met", "partly", "missing"):
            raise ValueError("Unknown judge verdict")
        if judgement.verdict == "missing" or judgement.line not in valid_ids or not judgement.line:
            labels = judgement.missing or requirement_labels(requirement)
            judgement = Judgement("missing", missing=labels, unchecked=judgement.unchecked)
        elif judgement.verdict == "partly" and not (judgement.missing or judgement.partial):
            judgement = Judgement("partly", judgement.line, partial=requirement_labels(requirement))
        checked.append(judgement)
    return checked


def score_requirements(must, nice):
    if not must:
        return None, "unscored"
    points = {"met": 2, "partly": 1, "missing": 0}
    score = Fraction(sum(points[item.verdict] for item in must), 2 * len(must)) * (80 if nice else 100)
    if nice:
        score += Fraction(sum(points[item.verdict] for item in nice) * 20, 2 * len(nice))
    rounded = int(score + Fraction(1, 2))
    band = "alert_and_draft" if rounded >= 85 else "list_with_gaps" if rounded >= 60 else "hide"
    return rounded, band


def _owner_confirmations(items, must, checks):
    labels = {label.casefold() for item in must for label in requirement_labels(item)}
    labels.update(name for name, (status, _) in checks.items() if status != "not_stated"
                  and name in {"start", "duration", "enrolment", "german"})
    for entry in items:
        item = entry["item"]
        lowered = item.casefold()
        item_labels = {label.casefold() for label in requirement_labels(item)}
        if ("availability" in lowered or "available" in lowered) and {"start", "duration"} & labels:
            yield item
        elif (item_labels & labels
              or any(re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", lowered) for label in labels)
              or any(re.search(r"(?<!\w)" + re.escape(item) + r"(?!\w)", requirement, re.I) for requirement in must)):
            yield item


def _evaluate(job_id, url, company, ad, cv, judge, today):
    must, nice = split_requirements(ad.get("description") or "")
    checks = blockers(ad, cv["profile"], today, must, nice)
    verdicts = validate_judgements(must + nice, judge.judge(must + nice, cv), cv["lines"])
    score, band = score_requirements(verdicts[:len(must)], verdicts[len(must):])
    blocked = any(status == "blocked" for status, _ in checks.values())
    action = "blocked" if blocked else ("review_by_hand" if score is None else band)
    confirm = [reason for status, reason in checks.values() if status == "confirm"]
    confirm.extend(_owner_confirmations(cv.get("owner_must_confirm", []), must, checks))
    missing = sorted({label for verdict in verdicts for label in verdict.missing}, key=str.casefold)
    partial = sorted({label for verdict in verdicts for label in verdict.partial} - set(missing), key=str.casefold)
    row = {
        "id": job_id, "company": company or ad.get("company") or "", "title": ad.get("title") or "",
        "location": ad.get("location") or "", "score": score, "band": band, "action": action,
        "blocked": blocked, "blockers": "; ".join(f"{name}={status}: {reason}"
                                                 for name, (status, reason) in checks.items()),
        "confirm": "; ".join(dict.fromkeys(confirm)), "must_count": len(must), "nice_count": len(nice),
        "unchecked": sum(verdict.unchecked for verdict in verdicts), "missing_skills": "; ".join(missing), "partly_skills": "; ".join(partial),
        "url": url or "",
    }
    text = {line["id"]: line["text"] for line in cv["lines"]}
    details = [(job_id, "must" if number < len(must) else "nice", requirement, verdict.verdict,
                verdict.line if verdict.verdict != "missing" else "",
                text.get(verdict.line, "") if verdict.verdict != "missing" else "")
               for number, (requirement, verdict) in enumerate(zip(must + nice, verdicts))]
    return row, missing, {verdict.line for verdict in verdicts if verdict.line}, details


COLUMNS = (
    "id", "company", "title", "location", "score", "band", "action", "blocked", "blockers",
    "confirm", "must_count", "nice_count", "unchecked", "missing_skills", "partly_skills", "url",
)
JUDGEMENT_COLUMNS = ("id", "kind", "requirement", "verdict", "line_id", "resume_line")
DRAFT_HEADER = "DRAFT - not sent. Review before use."


def _cell(value):
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t")):
        return "'" + value
    return value


def _private_file(path):
    def opener(name, flags):
        return os.open(name, flags, 0o600)
    return open(path, "x", encoding="utf-8", newline="", opener=opener)


def write_draft(path, evidence, lines):
    """A private draft quoting the CV lines that back the match. It contains CV text, so it stays local."""
    with _private_file(path) as draft:
        draft.write(DRAFT_HEADER + "\n\nRelevant CV evidence\n\n")
        for line in lines:
            if line["id"] in evidence:
                draft.write("> " + line["text"].replace("\n", "\n> ") + "\n\n")


def _write_outputs(out, results, lines):
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if out.is_symlink() or any(out.iterdir()):
        raise ValueError("Output directory must be empty and must not be a symlink")
    out.chmod(0o700)
    drafts = out / "drafts"
    drafts.mkdir(mode=0o700)
    counts, hidden = Counter(), Counter()
    with _private_file(out / "scores.csv") as scores, _private_file(out / "alerts.txt") as alerts:
        writer = csv.writer(scores)
        writer.writerow(COLUMNS)
        for row, missing, evidence, _ in results:
            writer.writerow([_cell(row[column]) for column in COLUMNS])
            counts.update(missing)
            if row["band"] == "hide":
                hidden.update(missing)
            if row["action"] != "alert_and_draft":
                continue
            display = " | ".join(" ".join(str(row[column]).split()) for column in
                                 ("id", "score", "company", "title", "location", "url"))
            alerts.write(display + "\n")
            write_draft(drafts / f"{row['id']}.md", evidence, lines)
    with _private_file(out / "judgements.csv") as output:
        writer = csv.writer(output)
        writer.writerow(JUDGEMENT_COLUMNS)
        for *_, details in results:
            writer.writerows([_cell(value) for value in detail] for detail in details)
    with _private_file(out / "missing_skills.csv") as output:
        writer = csv.writer(output)
        writer.writerow(("skill", "roles_missing", "hidden"))
        for label in sorted(counts, key=lambda skill: (-counts[skill], skill.casefold())):
            writer.writerow((_cell(label), counts[label], hidden[label]))


def _database_path(path):
    resolved = Path(path).resolve()
    if resolved.name == "career.db":
        raise ValueError("Refusing career.db. Use a copy such as career.copy.db.")
    return resolved


@contextmanager
def _read_only_database(path):
    wal = path.with_name(path.name + "-wal")
    if not wal.exists() or not wal.stat().st_size:
        # A standalone snapshot needs no SQLite journal or shared-memory files.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
            yield connection
        return
    # SQLite can modify shared memory even in read-only mode. Read a private
    # copy when committed transactions are still in the WAL.
    with tempfile.TemporaryDirectory(prefix="cv-match-wal-") as temporary:
        copy = Path(temporary) / path.name
        shutil.copyfile(path, copy)
        shutil.copyfile(wal, copy.with_name(wal.name))
        with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)) as connection:
            yield connection


def run(db, cv, out, today, judge=None):
    path = _database_path(db)
    if judge is None:
        judge = KeywordJudge()
    with _read_only_database(path) as connection:
        results = [
            _evaluate(job_id, url, company, json.loads(payload), cv, judge, today)
            for job_id, url, company, payload in connection.execute(
                "SELECT id, url, company, payload FROM career_jobs ORDER BY id"
            )
        ]
    results.sort(key=lambda result: (
        result[0]["score"] is None, -(result[0]["score"] or 0), result[0]["id"]
    ))
    _write_outputs(Path(out), results, cv["lines"])
    return [result[0] for result in results]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--cv", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args(argv)
    try:
        db = _database_path(args.db)
        with args.cv.open(encoding="utf-8") as file:
            cv = json.load(file)
        rows = run(db, cv, args.out, args.today)
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(f"{len(rows)} roles, {sum(row['blocked'] for row in rows)} blocked, "
          f"{sum(row['band'] == 'unscored' for row in rows)} unscored, "
          f"{sum(row['action'] == 'alert_and_draft' for row in rows)} alerts and drafts.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
