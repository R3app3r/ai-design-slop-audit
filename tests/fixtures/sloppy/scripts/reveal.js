// Fade sections in as they enter the viewport.
const io = new IntersectionObserver((entries) => {
  entries.forEach((e) => {
    if (e.isIntersecting) e.target.classList.add("visible");
  });
});
document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
