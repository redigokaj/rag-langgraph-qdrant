// Talking to the FastAPI backend. All URLs are relative ("/api/..."): in development the
// Vite dev server proxies them to FastAPI, in production FastAPI serves this app itself.
import type { AgentEvent, Health, RateLimit } from './types.ts'

export async function getHealth(): Promise<Health> {
  const r = await fetch('/api/health')
  if (!r.ok) throw new Error(`Backend not reachable (HTTP ${r.status})`)
  return r.json()
}

export async function getExamples(): Promise<string[]> {
  const r = await fetch('/api/examples')
  return r.ok ? r.json() : []
}

// Error thrown when the backend answers 429 (rate limit). Carries the seconds to wait.
export class RateLimitError extends Error {
  retryAfter: number
  constructor(message: string, retryAfter: number) {
    super(message)
    this.retryAfter = retryAfter
  }
}

async function errorDetail(r: Response): Promise<string> {
  const body = await r.json().catch(() => ({}))
  return typeof body.detail === 'string' ? body.detail : `HTTP ${r.status}`
}

/**
 * Ask the agent and receive its steps LIVE.
 *
 * The backend streams NDJSON: one JSON event per line. We read the body chunk by chunk,
 * cut it at newlines, and call onEvent(event) for every complete line.
 * `threadId` identifies the conversation: the backend remembers earlier turns with the same id.
 * Returns the rate-limit info from the response headers.
 */
export async function askStream(
  question: string,
  threadId: string,
  onEvent: (ev: AgentEvent) => void,
  signal?: AbortSignal,
): Promise<RateLimit> {
  const r = await fetch('/api/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, thread_id: threadId }),
    signal,
  })

  if (r.status === 429) {
    throw new RateLimitError(await errorDetail(r), Number(r.headers.get('Retry-After') ?? 60))
  }
  if (!r.ok || !r.body) throw new Error(await errorDetail(r))

  const rateLimit: RateLimit = {
    limit: Number(r.headers.get('X-RateLimit-Limit')),
    remaining: Number(r.headers.get('X-RateLimit-Remaining')),
  }

  const reader = r.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? '' // the last piece may be an incomplete line: keep it for the next chunk
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line) as AgentEvent)
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer) as AgentEvent)
  return rateLimit
}

// A new conversation id. crypto.randomUUID only exists in secure contexts (https/localhost),
// so fall back to Math.random when the app is opened over plain http on another host.
export const newThreadId = (): string =>
  globalThis.crypto?.randomUUID?.().replaceAll('-', '') ??
  Array.from({ length: 32 }, () => Math.floor(Math.random() * 16).toString(16)).join('')

// Forget a conversation on the backend ("reset memory").
export async function resetThread(threadId: string): Promise<void> {
  const r = await fetch(`/api/threads/${threadId}`, { method: 'DELETE' })
  if (!r.ok) throw new Error(await errorDetail(r))
}
