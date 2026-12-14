// Perilaku kecil tanpa skrip inline (CSP script-src 'self').
document.addEventListener("change", (e) => {
  const el = e.target.closest("[data-kirim-otomatis]");
  if (el && el.form) el.form.requestSubmit();
});

document.addEventListener("submit", (e) => {
  const pesan = e.target.getAttribute("data-konfirmasi");
  if (pesan && !window.confirm(pesan)) e.preventDefault();
});

document.addEventListener("click", (e) => {
  const salin = e.target.closest("[data-salin]");
  if (salin) {
    const sumber = document.querySelector(salin.getAttribute("data-salin"));
    if (sumber) {
      sumber.select();
      navigator.clipboard?.writeText(sumber.value).then(() => {
        const asli = salin.textContent;
        salin.textContent = "Tersalin";
        setTimeout(() => (salin.textContent = asli), 1500);
      });
    }
  }
  const menu = e.target.closest("[data-buka-menu]");
  if (menu) {
    const buka = menu.getAttribute("aria-expanded") !== "true";
    menu.setAttribute("aria-expanded", String(buka));
    document.getElementById(menu.getAttribute("aria-controls"))?.classList.toggle("terbuka", buka);
  }
  const demo = e.target.closest("[data-isi-demo]");
  if (demo) {
    const email = document.getElementById("id_username");
    const sandi = document.getElementById("id_password");
    if (email) email.value = demo.getAttribute("data-email") || "";
    if (sandi) sandi.value = demo.getAttribute("data-sandi") || "";
    email?.focus();
  }
});
