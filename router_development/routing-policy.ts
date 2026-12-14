/** Pure routing policy. No network, tools, persistence or model execution. */
export type Mode = 'AUTO' | 'LOCAL' | 'SMART' | 'DEEP THINK'
export type Route = 'native' | 'local' | 'cloud' | 'blocked' | 'approval'
export interface Usage { sessionRemaining: number; weeklyRemaining: number; checkedAt: number }
export interface Request {
  text: string
  mode: Mode
  now: number
  usage?: Usage
  localAvailable: boolean
  nativeAvailable: boolean
  localIsolationVerified: boolean
  hasAttachment?: boolean
  // True if a turn's meaning depends on earlier conversation or unresolved work.
  contextDependent?: boolean
  // Set only by a real owner confirmation for this exact request.
  cloudApproved?: boolean
}
export interface Decision { route: Route; reason: string; model?: string; provider?: string; reasoning?: 'low' | 'high'; allowance?: number }
const local = { model: 'qwen2.5:3b', provider: 'ollama' }
const cloud = { model: 'gpt-6.2-sol', provider: 'openai-codex' }
export function routeRequest(r: Request): Decision {
  const text = r.text.trim().toLowerCase().replace(/^(?:hey\s+)?jarvis[,!:\s]+/, '').replace(/[.!?]+$/, '').replace(/,\s*jarvis$/, '').trim()
  const native = /^(?:what (?:time|date) is it|what(?: is|'s) the (?:current )?(?:time|date)|what(?: is|'s) my (?:cpu|gpu) temperature|(?:calculate )?\d{1,8}\s*[+*\/-]\s*\d{1,8})$/.test(text)
  const simple = /^(?:hi|hello|hey|good morning|good afternoon|good evening|thank you|thanks|how are you|are you there|what is the german word for [a-z]{1,25})$/.test(text)
  if (!text && !r.hasAttachment) return { route: 'blocked', reason: 'Empty request' }
  if (r.mode !== 'SMART' && r.mode !== 'DEEP THINK' && native && !r.hasAttachment && !r.contextDependent && r.nativeAvailable)
    return { route: 'native', reason: 'Exact allowlisted deterministic task' }
  const localRoute = (): Decision => !r.localAvailable || !r.localIsolationVerified
    ? { route: 'blocked', reason: 'Local execution unavailable or isolation not verified' }
    : { route: 'local', ...local, reason: 'Local-only text processing' }
  if (r.mode === 'LOCAL') {
    if (/\b(?:news|weather|latest|search|browse|internet|website|internships)\b/.test(text)) return { route: 'blocked', reason: 'Live research unavailable in local-only text mode' }
    if (r.hasAttachment) return { route: 'blocked', reason: 'Local image handling not verified' }
    return localRoute()
  }
  if (r.mode === 'AUTO' && simple && !r.hasAttachment && !r.contextDependent && r.localAvailable && r.localIsolationVerified) return localRoute()
  const u = r.usage
  const valid = u && [u.sessionRemaining, u.weeklyRemaining].every(x => Number.isFinite(x) && x >= 0 && x <= 100) && Number.isFinite(u.checkedAt) && r.now >= u.checkedAt && r.now - u.checkedAt <= 5 * 60_000
  const allowance = valid ? Math.min(u!.sessionRemaining, u!.weeklyRemaining) : undefined
  if (allowance === 0) return { route: 'blocked', reason: 'Cloud allowance exhausted; select LOCAL if appropriate', allowance }
  if ((allowance === undefined || allowance < 25) && !r.cloudApproved)
    return { route: 'approval', reason: allowance === undefined ? 'Usage unavailable or stale; confirm cloud request' : 'Cloud allowance reserved; confirm cloud request', allowance }
  return { route: 'cloud', ...cloud, reasoning: r.mode === 'DEEP THINK' ? 'high' : 'low', reason: r.mode === 'AUTO' ? 'Complex or uncertain request' : 'Explicit cloud mode', allowance }
}
