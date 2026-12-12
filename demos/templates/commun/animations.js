// Interactions communes à tous les modèles de démo (GSAP + ScrollTrigger). Voir les DESIGN.md.
// Règle : sans JavaScript, ou avec "réduire les animations", tout le contenu est déjà visible et juste.

// Formulaire de démonstration : on montre ce qui se passera, sans rien envoyer
var formulaire = document.querySelector("form[data-demo]");
if (formulaire) formulaire.addEventListener("submit", function (e) {
  e.preventDefault();
  formulaire.querySelector(".message-demo").hidden = false;
});

// Horaires : la ligne d'aujourd'hui en gras (Google donne lundi en premier)
var lignes = document.querySelectorAll(".horaires tr");
if (lignes.length === 7) lignes[(new Date().getDay() + 6) % 7].classList.add("aujourdhui");

// Visionneuse de photos : marche même sans GSAP
var visionneuse = document.querySelector(".visionneuse");
document.querySelectorAll("[data-grand]").forEach(function (b) {
  b.addEventListener("click", function () {
    visionneuse.querySelector("img").src = b.dataset.grand;
    visionneuse.showModal();
    if (window.gsap && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      gsap.fromTo(visionneuse.querySelector("img"), { scale: .9, opacity: 0 }, { scale: 1, opacity: 1, duration: .4, ease: "power3.out" });
    }
  });
});
if (visionneuse) visionneuse.addEventListener("click", function (e) { if (e.target === this) this.close(); });

window.addEventListener("load", function () {
  // "?statique" dans l'adresse : pas d'animation (captures d'écran de contrôle)
  if (!window.gsap || matchMedia("(prefers-reduced-motion: reduce)").matches || location.search.indexOf("statique") > -1) return;
  gsap.registerPlugin(ScrollTrigger);
  var langue = document.documentElement.lang;
  var ordinateur = matchMedia("(min-width: 900px)").matches;

  // 1. Arrivée : la photo recule doucement, le numéro (ou le nom) se colle lettre par lettre
  var tl = gsap.timeline({ defaults: { ease: "power3.out" } });
  if (document.querySelector(".fond-heros img")) tl.from(".fond-heros img", { scale: 1.15, duration: 2.2, ease: "power2.out" }, 0);
  if (document.querySelector(".photo-heros img")) tl.from(".photo-heros img", { clipPath: "inset(100% 0 0 0)", scale: 1.15, duration: 1.1, ease: "power4.out" }, .1);
  if (document.querySelector("[data-lettres] .c")) tl.from("[data-lettres] .c", { yPercent: 110, duration: .7, stagger: .03 }, .2);
  tl.from(".heros .etoiles .pleine", { width: 0, duration: .9, ease: "power2.out" }, .5)
    .from(".heros .actions > *", { y: 20, opacity: 0, duration: .6, stagger: .1 }, .6);

  // 2. Photo du haut : effet de profondeur au défilement
  var photoHaut = document.querySelector(".fond-heros img, .photo-heros img");
  if (photoHaut) gsap.to(photoHaut, { yPercent: 12, ease: "none",
    scrollTrigger: { trigger: ".heros", start: "top top", end: "bottom top", scrub: true } });

  // 3. Titres de section : les mots montent un par un quand on arrive dessus
  document.querySelectorAll("[data-titre]").forEach(function (h) {
    h.innerHTML = h.textContent.trim().split(/\s+/).map(function (m) {
      return '<span class="mot" style="display:inline-block;overflow:hidden;vertical-align:top"><span style="display:inline-block">' + m + "</span></span>";
    }).join(" ");
    gsap.from(h.querySelectorAll(".mot > span"), { yPercent: 105, duration: .8, stagger: .06, ease: "power4.out",
      scrollTrigger: { trigger: h, start: "top 85%" } });
  });

  // 4. Compteurs : la note et le nombre d'avis montent quand ils apparaissent
  document.querySelectorAll(".chiffres [data-compteur], .heros [data-compteur]").forEach(function (el) {
    var fin = parseFloat(el.dataset.compteur), dec = parseInt(el.dataset.decimales || "0", 10), o = { n: 0 };
    // On réserve la largeur finale pour que rien ne bouge pendant que le chiffre monte
    el.style.display = "inline-block";
    el.style.fontVariantNumeric = "tabular-nums";
    el.style.minWidth = el.getBoundingClientRect().width + "px";
    gsap.to(o, { n: fin, duration: 1.6, ease: "power2.out",
      scrollTrigger: { trigger: el, start: "top 90%" },
      onUpdate: function () { el.textContent = o.n.toLocaleString(langue, { minimumFractionDigits: dec, maximumFractionDigits: dec }); } });
  });

  // 5. Cartes d'avis et étapes : arrivée en cascade
  ["ul.avis li", ".etapes li"].forEach(function (sel) {
    var els = document.querySelectorAll(sel);
    if (els.length) gsap.from(els, { y: 40, opacity: 0, duration: .8, stagger: .12, ease: "power3.out",
      scrollTrigger: { trigger: els[0].parentNode, start: "top 80%" } });
  });

  // 6. Ligne des étapes : elle se dessine pendant qu'on fait défiler
  var trait = document.querySelector(".trait");
  if (trait) gsap.fromTo(trait, ordinateur ? { scaleX: 0 } : { scaleY: 0 }, Object.assign(ordinateur ? { scaleX: 1 } : { scaleY: 1 },
    { ease: "none", scrollTrigger: { trigger: ".etapes", start: "top 75%", end: "bottom 60%", scrub: true } }));

  // 7. Réalisations (ordinateur) : la galerie défile à l'horizontale pendant qu'on descend
  var galerie = document.querySelector(".galerie");
  if (galerie && ordinateur) {
    galerie.style.overflow = "visible";
    var distance = function () { return Math.max(0, galerie.scrollWidth - window.innerWidth); };
    if (distance() > 40) gsap.to(galerie, { x: function () { return -distance(); }, ease: "none",
      scrollTrigger: { trigger: ".realisations", start: "center center", end: function () { return "+=" + distance(); },
        pin: true, scrub: 1, invalidateOnRefresh: true } });
  }

  // 8. Barre d'appel (mobile) : elle arrive quand le gros numéro (ou le nom) sort de l'écran
  var barre = document.querySelector(".barre");
  if (barre && getComputedStyle(barre).display !== "none" && document.querySelector("[data-declencheur-barre]")) {
    gsap.set(barre, { yPercent: 120 });
    ScrollTrigger.create({ trigger: "[data-declencheur-barre]", start: "bottom top",
      onEnter: function () { gsap.to(barre, { yPercent: 0, duration: .5, ease: "back.out(1.6)" }); },
      onLeaveBack: function () { gsap.to(barre, { yPercent: 120, duration: .3, ease: "power2.in" }); } });
  }

  // 9. Boutons "aimantés" à la souris (ordinateur uniquement)
  if (matchMedia("(pointer: fine)").matches) {
    document.querySelectorAll(".bouton").forEach(function (b) {
      var x = gsap.quickTo(b, "x", { duration: .45, ease: "power3.out" });
      var y = gsap.quickTo(b, "y", { duration: .45, ease: "power3.out" });
      b.addEventListener("mousemove", function (e) {
        var r = b.getBoundingClientRect();
        x((e.clientX - r.left - r.width / 2) * .3);
        y((e.clientY - r.top - r.height / 2) * .4);
      });
      b.addEventListener("mouseleave", function () { x(0); y(0); });
    });
  }
});
