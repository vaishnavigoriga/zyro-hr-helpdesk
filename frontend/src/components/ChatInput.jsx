import { useState } from "react";

const MAX = 500;

export default function ChatInput({ onSend, disabled }) {
  const [value, setValue] = useState("");

  function submit(e) {
    e.preventDefault();
    if (!value.trim() || disabled) return;
    onSend(value);
    setValue("");
  }

  return (
    <form className="input-bar" onSubmit={submit}>
      <input
        type="text"
        value={value}
        maxLength={MAX}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Ask an HR question…"
        aria-label="Your question"
        autoFocus
      />
      <button className="btn-primary" type="submit" disabled={disabled || !value.trim()}>
        Send
      </button>
    </form>
  );
}
