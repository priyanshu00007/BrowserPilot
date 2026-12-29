(() => {
  const text = (document.body?.innerText || "").slice(0, 4500);
  const emails = [...new Set((text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || []))].slice(0, 5);
  const phones = [...new Set((text.match(/(?:\+91[\s-]?)?[6-9]\d{9}/g) || []))].slice(0, 5);
  return { url: window.location.href, text, emails, phones };
})();