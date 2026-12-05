// en las listas con panel de detalle, toda la fila abre el detalle, no solo el enlace
document.querySelectorAll('.tabla--elegible tbody tr').forEach((fila) => {
  const enlace = fila.querySelector('a');
  if (!enlace) return;
  fila.addEventListener('click', (e) => {
    // ctrl+clic, texto seleccionado o un control propio de la fila se dejan como estan
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest('a, button, input')) return;
    if (window.getSelection().toString()) return;
    enlace.click();
  });
});
