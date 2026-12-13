import ReactMarkdown from "react-markdown";

export default function MessageBubble({ message }) {
  const { role, text, sources = [], error, found, welcome } = message;
  if (role === "user") {
    return (
      <div className="row row-user">
        <div className="bubble bubble-user">{text}</div>
      </div>
    );
  }
  return (
    <div className="row">
      <div className="avatar" aria-hidden="true">HR</div>
      <div className={`bubble bubble-ai${error ? " bubble-error" : ""}`}>
        {welcome ? (
          text.split("\n").map((line, i) => <p key={i}>{line}</p>)
        ) : (
          <ReactMarkdown>{text}</ReactMarkdown>
        )}
        {found && sources.length > 0 && (
          <div className="sources">
            <span className="sources-label">Sources</span>
            {sources.map((s) => (
              <a
                key={`${s.source}-${s.page}`}
                className="chip"
                href={`/api/documents/${encodeURIComponent(s.source)}#page=${s.page}`}
                target="_blank"
                rel="noopener noreferrer"
                title={`Open ${s.title}, page ${s.page}: "${s.snippet}…"`}
              >
                <span aria-hidden="true">📄</span> {s.title} · p.{s.page}
              </a>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
