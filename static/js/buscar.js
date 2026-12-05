// busca mientras se escribe: pide la misma pagina con el texto nuevo y cambia solo las partes
// que dice data-en-vivo, asi el cursor se queda en el buscador
document.querySelectorAll('form[data-en-vivo]').forEach((form) => {
  const campo = form.querySelector('input[name="q"]');
  const partes = form.dataset.enVivo.split(',').map((s) => s.trim());
  let espera;
  let pedido;

  campo.addEventListener('input', () => {
    clearTimeout(espera);
    espera = setTimeout(async () => {
      const url = new URL(form.getAttribute('action') || location.pathname, location.href);
      url.search = new URLSearchParams(new FormData(form)).toString();
      if (pedido) pedido.abort();
      pedido = new AbortController();
      try {
        const respuesta = await fetch(url, { signal: pedido.signal });
        if (!respuesta.ok) return;
        const nueva = new DOMParser().parseFromString(await respuesta.text(), 'text/html');
        partes.forEach((selector) => {
          const vieja = document.querySelector(selector);
          const otra = nueva.querySelector(selector);
          if (vieja && otra) vieja.replaceWith(otra);
        });
        history.replaceState(null, '', url);
        campo.dataset.buscado = campo.value;
      } catch (error) {
        if (error.name !== 'AbortError') throw error;
      }
    }, 250);
  });
});
