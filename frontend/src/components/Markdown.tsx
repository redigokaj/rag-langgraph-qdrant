// Renders the agent's Markdown. react-markdown lets us choose the element for every
// Markdown construct, so each one gets its Tailwind classes here.
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm' // GitHub extras: tables, strikethrough, task lists

const components: Components = {
  p: (props) => <p className="my-2 first:mt-0 last:mb-0" {...props} />,
  h1: (props) => <h3 className="mt-3 mb-1 text-base font-bold" {...props} />,
  h2: (props) => <h3 className="mt-3 mb-1 text-base font-bold" {...props} />,
  h3: (props) => <h4 className="mt-3 mb-1 font-semibold" {...props} />,
  ul: (props) => <ul className="my-2 list-disc space-y-1 pl-6" {...props} />,
  ol: (props) => <ol className="my-2 list-decimal space-y-1 pl-6" {...props} />,
  a: (props) => <a className="text-accent underline underline-offset-2" target="_blank" rel="noreferrer" {...props} />,
  strong: (props) => <strong className="font-semibold" {...props} />,
  table: (props) => (
    <div className="my-2 max-w-full overflow-x-auto">
      <table className="border-collapse text-sm" {...props} />
    </div>
  ),
  th: (props) => <th className="border border-line bg-surface-2 px-2.5 py-1 text-left font-semibold" {...props} />,
  td: (props) => <td className="border border-line px-2.5 py-1 align-top" {...props} />,
  pre: (props) => <pre className="my-2 overflow-x-auto rounded-md bg-surface-2 p-2.5 text-xs" {...props} />,
  code: (props) => <code className="rounded bg-surface-2 px-1 font-mono text-[0.9em]" {...props} />,
  blockquote: (props) => <blockquote className="my-2 border-l-2 border-line pl-3 text-muted" {...props} />,
}

export default function Markdown({ children, small = false }: { children: string; small?: boolean }) {
  return (
    <div className={`break-words ${small ? 'text-[13px]' : 'text-[15px]'} leading-relaxed`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {children}
      </ReactMarkdown>
    </div>
  )
}
