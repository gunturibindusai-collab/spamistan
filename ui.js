export const el = (tag, text = "") =>
  Object.assign(document.createElement(tag), { textContent: text });
export function button(label, click) {
  const node = el("button", label);
  node.type = "button";
  node.addEventListener("click", click);
  return node;
}
export function formatted(text) {
  const node = el("p");
  const pattern = /(https?:\/\/[^\s<>]+|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  for (const part of text.split(pattern)) {
    if (/^https?:\/\//.test(part)) {
      const a = el("a", part);
      a.href = part;
      a.rel = "noreferrer";
      node.append(a);
    } else if (part.startsWith("**") && part.endsWith("**"))
      node.append(el("strong", part.slice(2, -2)));
    else if (part.startsWith("*") && part.endsWith("*"))
      node.append(el("em", part.slice(1, -1)));
    else if (part.startsWith("`") && part.endsWith("`"))
      node.append(el("code", part.slice(1, -1)));
    else node.append(part);
  }
  return node;
}
