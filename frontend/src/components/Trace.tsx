// Shows one agent run: every tool call, its result, and the final Markdown answer.
import type { AgentEvent, KnowledgeHit, Run, ToolName } from '../types.ts'
import Markdown from './Markdown.tsx'

// Full class names written out: Tailwind only generates classes it can find in the source.
export const TOOLS: Record<ToolName, { label: string; text: string; border: string; dot: string }> = {
  company_knowledge_search: { label: 'Company knowledge', text: 'text-kb', border: 'border-l-kb', dot: 'bg-kb' },
  wikipedia_search: { label: 'Wikipedia', text: 'text-wiki', border: 'border-l-wiki', dot: 'bg-wiki' },
  llm_reasoning: { label: 'LLM reasoning', text: 'text-reason', border: 'border-l-reason', dot: 'bg-reason' },
}
const toolInfo = (name: string) =>
  TOOLS[name as ToolName] ?? { label: name, text: 'text-muted', border: 'border-l-muted', dot: 'bg-muted' }

export function Spinner() {
  return (
    <span
      aria-label="running"
      className="inline-block size-3.5 animate-spin rounded-full border-2 border-line border-t-accent motion-reduce:[animation-duration:3s]"
    />
  )
}

// The knowledge tool returns JSON (a list of chunks): show it as a list of hits.
function KnowledgeHits({ content }: { content: string }) {
  let hits: KnowledgeHit[]
  try {
    hits = JSON.parse(content)
  } catch {
    return <RawText>{content}</RawText>
  }
  return (
    <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-[13px]">
      {hits.map((h, i) => (
        <li key={i}>
          <div className="text-xs text-muted">
            <span className="font-mono">{h.source}</span>
            {h.section && <span> · {h.section}</span>}
            <span
              title="Cosine similarity (1 = identical meaning)"
              className="ml-2 rounded border border-line bg-surface px-1.5"
            >
              {h.score}
            </span>
          </div>
          <div className="break-words">{h.text.split('\n').slice(1).join(' ') || h.text}</div>
        </li>
      ))}
    </ol>
  )
}

function RawText({ children }: { children: string }) {
  return (
    <pre className="mt-2 max-h-64 overflow-auto font-mono text-xs break-words whitespace-pre-wrap text-muted">
      {children}
    </pre>
  )
}

function ToolResult({ name, content }: { name: ToolName; content: string }) {
  if (name === 'company_knowledge_search') return <KnowledgeHits content={content} />
  if (name === 'llm_reasoning')
    return (
      <div className="mt-2">
        <Markdown small>{content}</Markdown>
      </div>
    )
  return <RawText>{content}</RawText>
}

type ToolCall = Extract<AgentEvent, { type: 'tool_call' }>
type ToolResultEvent = Extract<AgentEvent, { type: 'tool_result' }>
interface Step {
  call: ToolCall | null
  result: ToolResultEvent | null
}

// Pair every tool_call with the tool_result that follows it (same tool, in order).
function buildSteps(events: AgentEvent[]): Step[] {
  const steps: Step[] = []
  for (const ev of events) {
    if (ev.type === 'tool_call') steps.push({ call: ev, result: null })
    else if (ev.type === 'tool_result') {
      const open = steps.find((s) => !s.result && s.call?.name === ev.name)
      if (open) open.result = ev
      else steps.push({ call: null, result: ev })
    }
  }
  return steps
}

// Small helper: find the first event of a given type, correctly typed.
function findEvent<T extends AgentEvent['type']>(events: AgentEvent[], type: T) {
  return events.find((e): e is Extract<AgentEvent, { type: T }> => e.type === type)
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

export default function Trace({ run }: { run: Run }) {
  const { events, status } = run
  const steps = buildSteps(events)
  const answer = findEvent(events, 'answer')
  const error = findEvent(events, 'error')
  const done = findEvent(events, 'done')

  return (
    <div className="flex flex-col gap-2.5">
      {steps.map((s, i) => {
        const name = (s.call ?? s.result)!.name
        const t = toolInfo(name)
        return (
          <div key={i} className={`rounded-lg border border-l-4 border-line bg-surface-2 px-3 py-2.5 ${t.border}`}>
            <div className="flex items-center gap-2">
              <span className={`text-[13px] font-bold ${t.text}`}>{t.label}</span>
              {s.call && <span className="text-xs text-muted">round {s.call.step}</span>}
              {!s.result && <Spinner />}
            </div>
            {s.call && (
              <div className="mt-1 text-sm break-words">
                {Object.entries(s.call.args).map(([k, v]) => (
                  <div key={k}>
                    <span className="mr-1 font-mono text-xs text-muted">{k}</span>
                    {String(v)}
                  </div>
                ))}
              </div>
            )}
            {s.result && (
              <details className="mt-1.5">
                <summary className="cursor-pointer text-[13px] text-muted">Result</summary>
                <ToolResult name={name} content={s.result.content} />
              </details>
            )}
          </div>
        )
      })}

      {status === 'running' && !answer && (
        <div className="flex items-center gap-2 text-sm text-muted">
          <Spinner /> {steps.length ? 'Agent is thinking…' : 'Agent is planning…'}
        </div>
      )}

      {answer && (
        <div className="rounded-lg border border-ok px-3.5 py-3">
          <div className="mb-1.5 text-[13px] font-bold tracking-wide text-ok uppercase">
            Answer
            {answer.node === 'final_answer' && (
              <span className="ml-2 font-semibold tracking-normal text-warn normal-case">
                step limit reached: forced answer
              </span>
            )}
          </div>
          <Markdown>{answer.content}</Markdown>
        </div>
      )}

      {error && <div className="rounded-lg border border-bad px-3 py-2.5 break-words text-bad">{error.message}</div>}

      {done && (
        <div className="text-xs text-muted">
          {done.seconds}s · {plural(done.steps, 'agent round')} · {plural(steps.length, 'tool call')}
        </div>
      )}
    </div>
  )
}
