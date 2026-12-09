import { useEffect, useRef, useState, type FormEvent } from 'react'
import { askStream, getExamples, getHealth, newThreadId, RateLimitError, resetThread } from './api.ts'
import Trace, { TOOLS } from './components/Trace.tsx'
import type { AgentEvent, Health, RateLimit, Run } from './types.ts'

const pill = 'rounded-full border border-line bg-surface px-2.5 py-0.5 text-xs text-muted'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [backendError, setBackendError] = useState('')
  const [examples, setExamples] = useState<string[]>([])
  const [question, setQuestion] = useState('')
  const [runs, setRuns] = useState<Run[]>([]) // newest first
  const [rate, setRate] = useState<RateLimit | null>(null)
  const [cooldown, setCooldown] = useState(0) // seconds until we may call again (after a 429)
  const abortRef = useRef<AbortController | null>(null)
  // The conversation id: every question sent with it is remembered by the agent.
  // Kept in memory only, so reloading the page also starts a fresh conversation.
  const [threadId, setThreadId] = useState(newThreadId)

  const refreshHealth = () =>
    getHealth()
      .then((h) => {
        setHealth(h)
        setRate(h.rate_limit)
        setBackendError('')
      })
      .catch((e: Error) => setBackendError(e.message))

  useEffect(() => {
    refreshHealth()
    getExamples().then(setExamples).catch(() => {})
  }, [])

  // Count down the cooldown once per second, then refresh the real limit from the backend.
  useEffect(() => {
    if (cooldown <= 0) return
    const t = setTimeout(() => {
      if (cooldown === 1) refreshHealth()
      setCooldown(cooldown - 1)
    }, 1000)
    return () => clearTimeout(t)
  }, [cooldown])

  const running = runs[0]?.status === 'running'
  const blocked = cooldown > 0

  const updateRun = (id: number, fn: (r: Run) => Run) => setRuns((rs) => rs.map((r) => (r.id === id ? fn(r) : r)))
  const addEvent = (id: number, ev: AgentEvent) => updateRun(id, (r) => ({ ...r, events: [...r.events, ev] }))

  async function ask(q: string) {
    q = q.trim()
    if (!q || running || blocked) return
    const id = Date.now()
    setRuns((rs) => [{ id, question: q, events: [], status: 'running' }, ...rs])
    setQuestion('')
    abortRef.current = new AbortController()
    try {
      setRate(await askStream(q, threadId, (ev) => addEvent(id, ev), abortRef.current.signal))
      updateRun(id, (r) => ({ ...r, status: 'done' }))
    } catch (e) {
      const err = e as Error
      if (err instanceof RateLimitError) {
        setCooldown(err.retryAfter)
        setRate((r) => (r ? { ...r, remaining: 0 } : r))
      }
      const message = err.name === 'AbortError' ? 'Stopped by you.' : err.message
      updateRun(id, (r) => ({ ...r, status: 'error', events: [...r.events, { type: 'error', message }] }))
    }
  }

  // Start over: forget the conversation on the backend, clear the screen, use a new id.
  // The backend call is best effort: the new id alone already means "no memory".
  function resetMemory() {
    resetThread(threadId).catch(() => {})
    setThreadId(newThreadId())
    setRuns([])
    setQuestion('')
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    ask(question)
  }

  return (
    <div className="mx-auto max-w-[920px] px-4 pt-6 pb-16">
      <header className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div
            aria-hidden="true"
            className="grid size-10 place-items-center rounded-lg bg-accent text-xl font-extrabold text-white italic"
          >
            N
          </div>
          <div>
            <h1 className="text-[19px] font-bold tracking-tight">Lorem Car Motors · Agent Lab</h1>
            <p className="text-[13px] text-muted">LangGraph agent · Qdrant · Groq · Wikipedia</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {health && <span className={pill} title="Chunks in Qdrant">{health.chunks} chunks</span>}
          {health && (
            <span className={`${pill} font-mono`} title={`Reasoning model: ${health.reasoning_model}`}>
              {health.agent_model}
            </span>
          )}
          {rate && (
            <span
              title="Backend limit, shared by all clients"
              className={`${pill} ${rate.remaining === 0 ? 'border-bad text-bad' : ''}`}
            >
              {blocked ? `rate limited · ${cooldown}s` : `${rate.remaining}/${rate.limit} calls left this minute`}
            </span>
          )}
        </div>
      </header>

      {backendError && (
        <div className="mb-4 rounded-lg border border-bad px-3 py-2.5 text-bad">
          {backendError}. Start it with <code className="font-mono">uv run python -m app.api</code>.
        </div>
      )}

      <form onSubmit={onSubmit} className="flex flex-col gap-2 sm:flex-row">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              ask(question)
            }
          }}
          placeholder="Ask about Lorem Car Motors, Formula 1, or both…  (Enter to send, Shift+Enter for a new line)"
          rows={2}
          maxLength={1000}
          className="min-w-0 flex-1 resize-y rounded-[10px] border border-line bg-surface px-3 py-2.5 placeholder:text-muted focus:outline-2 focus:outline-offset-1 focus:outline-accent"
        />
        {running ? (
          <button
            type="button"
            onClick={() => abortRef.current?.abort()}
            className="cursor-pointer rounded-[10px] border border-line bg-surface-2 px-5 py-2.5 font-semibold"
          >
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!question.trim() || blocked}
            className="cursor-pointer rounded-[10px] bg-accent px-5 py-2.5 font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-45"
          >
            Ask
          </button>
        )}
      </form>

      <div className="mx-0.5 mt-3 flex flex-wrap items-center gap-3.5 text-xs text-muted">
        {Object.values(TOOLS).map((t) => (
          <span key={t.label} className="flex items-center gap-1.5">
            <i className={`inline-block size-2.5 rounded-[3px] ${t.dot}`} />
            {t.label}
          </span>
        ))}
        <span className="ml-auto flex items-center gap-2">
          <span title="The agent remembers the earlier questions and answers of this conversation">
            {runs.length === 0
              ? 'New conversation'
              : `Remembering ${runs.length} ${runs.length === 1 ? 'turn' : 'turns'}`}
          </span>
          <button
            type="button"
            onClick={resetMemory}
            disabled={running || runs.length === 0}
            title="Forget this conversation and start over"
            className="cursor-pointer rounded-full border border-line bg-surface px-2.5 py-0.5 text-xs enabled:hover:border-bad enabled:hover:text-bad disabled:cursor-not-allowed disabled:opacity-45"
          >
            Reset memory
          </button>
        </span>
      </div>

      {examples.length > 0 && (
        <div className="mt-3.5 mb-6 flex flex-wrap gap-1.5">
          {examples.map((q) => (
            <button
              key={q}
              disabled={running || blocked}
              onClick={() => ask(q)}
              className="max-w-full cursor-pointer rounded-full border border-line bg-surface px-3 py-1 text-left text-[13px] enabled:hover:border-accent disabled:cursor-not-allowed disabled:opacity-45"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      <main>
        {runs.length === 0 && (
          <p className="py-10 text-center text-muted">
            Pick an example or ask a question. Each tool call appears here as it happens. Follow-up questions keep the context of this conversation.
          </p>
        )}
        {runs.map((run, i) =>
          i === 0 ? (
            <section key={run.id} className="mb-3.5 rounded-[10px] border border-line bg-surface px-4.5 py-4">
              <h2 className="mb-3 font-semibold">{run.question}</h2>
              <Trace run={run} />
            </section>
          ) : (
            <details key={run.id} className="group mb-3.5 rounded-[10px] border border-line bg-surface px-4.5 py-4">
              <summary className="cursor-pointer font-semibold text-muted group-open:mb-3 group-open:text-ink">
                {run.question}
              </summary>
              <Trace run={run} />
            </details>
          ),
        )}
      </main>
    </div>
  )
}
