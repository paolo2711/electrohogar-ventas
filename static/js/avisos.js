// los avisos que no piden nada se van solos; los de error y los que traen la boleta se quedan
setTimeout(() => document.querySelectorAll('.mensaje[data-se-va="si"]').forEach((m) => {
  m.classList.add('se-va');
  setTimeout(() => m.remove(), 300);
}), 6000);
