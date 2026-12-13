// Just starting points - every answer still comes from the RAG backend.
const EXAMPLES = [
  "What is the leave policy?",
  "What are the employee benefits?",
  "What is the work-from-home policy?",
  "How does travel reimbursement work?",
];

export default function SuggestedQuestions({ onPick, disabled }) {
  return (
    <div className="suggestions">
      <div className="suggestions-title">Try asking</div>
      <div className="suggestions-list">
        {EXAMPLES.map((q) => (
          <button key={q} className="suggestion" onClick={() => onPick(q)} disabled={disabled}>
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}
