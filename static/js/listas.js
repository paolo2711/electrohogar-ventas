// en las listas con panel de detalle, toda la fila abre el detalle, no solo el enlace.
// va delegado en el documento porque la busqueda en vivo reemplaza las filas
document.addEventListener('click', (e) => {
  const fila = e.target.closest('.tabla--elegible tbody tr');
  if (!fila) return;
  // ctrl+clic, texto seleccionado o un control propio de la fila se dejan como estan
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest('a, button, input')) return;
  if (window.getSelection().toString()) return;
  const enlace = fila.querySelector('a');
  if (enlace) enlace.click();
});
