"""The `german` chat tool. Lessons, storage and rules are in research_agent/german_tutor.py.

It writes only hermes_data/german/german.db. Speech is played and recorded in memory, never saved to a file.
"""

import asyncio
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from hermes_constants import get_hermes_home

# Install this folder as a symlink: resolve() then finds the repository that holds the tutor.
sys.path.append(str(Path(__file__).resolve().parents[2] / "research_agent"))
import german_tutor as tutor  # noqa: E402

VOICE = "de-DE-KatjaNeural"
SCHEMA = {
    "name": "german",
    "description": (
        "The owner's German tutor (A2 to B1). Map plain requests to actions: 'check my level' -> placement "
        "then placement_answer; 'start my German lesson' -> lesson then lesson_answer; 'review my words' -> "
        "review then review_answer; 'give me a writing task' -> writing_task, and the owner's text -> "
        "writing_submit; 'practise speaking' -> speak (plays a question aloud on the laptop and records the "
        "answer from the microphone); 'how am I doing' -> progress. Pass the owner's answers unchanged, never "
        "your own. Show corrections and tables as returned. Only the owner's German text is sent for correction."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(tutor.ACTIONS)},
            "answers": {"type": "array", "items": {"type": "string"},
                        "description": "The owner's answers, in order, for placement_answer or lesson_answer."},
            "card_answers": {"type": "object", "additionalProperties": {"type": "string"},
                             "description": "For review_answer: card id -> the owner's answer."},
            "text": {"type": "string", "description": "The owner's German text, for writing_submit."},
            "seconds": {"type": "integer", "description": "Recording length for speak, 5-60 (default 20)."},
        },
        "required": ["action"],
        "additionalProperties": False,
    },
}


def _ask_model(system, text):
    from agent.auxiliary_client import call_llm, extract_content_or_reasoning

    response = call_llm(task="german_tutor", temperature=0.2, max_tokens=2000,
                        messages=[{"role": "system", "content": system}, {"role": "user", "content": text}])
    return extract_content_or_reasoning(response)


def _say(text):
    import edge_tts

    async def collect():
        audio = bytearray()
        async for chunk in edge_tts.Communicate(text, VOICE).stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])
        return bytes(audio)

    audio = asyncio.run(collect())
    subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-i", "pipe:0"],
                   input=audio, timeout=60, check=False)


def _listen(seconds):
    # Raw 16 kHz mono PCM on stdout; nothing is written to disk.
    result = subprocess.run(["timeout", str(seconds), "parecord", "--raw", "--format=s16le", "--rate=16000",
                             "--channels=1"], capture_output=True, timeout=seconds + 10, check=False)
    return result.stdout


_MODEL = None


def _transcribe(raw):
    global _MODEL
    import numpy
    from faster_whisper import WhisperModel

    if _MODEL is None:  # the multilingual base model already in the local cache; no download
        _MODEL = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True)
    audio = numpy.frombuffer(raw, dtype=numpy.int16).astype(numpy.float32) / 32768.0
    segments, _ = _MODEL.transcribe(audio, language="de", vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments)


def handle(args, **_context):
    try:
        result = tutor.run(get_hermes_home(), args, ask_model=_ask_model, say=_say, listen=_listen,
                           transcribe=_transcribe)
        return json.dumps({"success": True, **result}, ensure_ascii=False)
    except (OSError, sqlite3.Error, ValueError, KeyError, subprocess.SubprocessError) as error:
        return json.dumps({"success": False, "error": f"German tutor: {error}"}, ensure_ascii=False)


def register(ctx) -> None:
    ctx.register_tool(name="german", toolset="german", schema=SCHEMA, handler=handle,
                      description="Owner's German tutor (A2 to B1)")
