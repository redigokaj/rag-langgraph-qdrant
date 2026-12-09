// Shapes of the data sent by the FastAPI backend (see app/runner.py and app/api.py).

export type ToolName = 'company_knowledge_search' | 'wikipedia_search' | 'llm_reasoning'

// One event of an agent run. `type` tells TypeScript which other fields exist
// (a "discriminated union"): after `if (ev.type === 'tool_call')`, ev.args is known.
export type AgentEvent =
  | { type: 'start'; question: string }
  | { type: 'tool_call'; node: string; step: number; name: ToolName; args: Record<string, unknown> }
  | { type: 'tool_result'; node: string; name: ToolName; content: string }
  | { type: 'answer'; node: 'agent' | 'final_answer'; content: string }
  | { type: 'done'; seconds: number; steps: number }
  | { type: 'error'; message: string }

export interface RateLimit {
  limit: number
  remaining: number
  window_seconds?: number
  reset_seconds?: number
}

export interface Health {
  status: string
  chunks: number
  agent_model: string
  reasoning_model: string
  rate_limit: RateLimit
}

// One chunk returned by company_knowledge_search
export interface KnowledgeHit {
  source: string
  section: string
  score: number
  text: string
}

export interface Run {
  id: number
  question: string
  events: AgentEvent[]
  status: 'running' | 'done' | 'error'
}
