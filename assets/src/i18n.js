// One source, two languages: open page.html#ko and every [data-ko] element swaps its text.
if (location.hash === "#ko") {
  document.addEventListener("DOMContentLoaded", () => {
    document.body.classList.add("ko");
    document.querySelectorAll("[data-ko]").forEach(e => { e.innerHTML = e.dataset.ko; });
  });
}
