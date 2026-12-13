export default function TypingIndicator() {
  return (
    <div className="row" role="status" aria-label="Assistant is typing">
      <div className="avatar" aria-hidden="true">HR</div>
      <div className="bubble bubble-ai typing">
        <span /><span /><span />
      </div>
    </div>
  );
}
