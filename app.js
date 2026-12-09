(() => {
  const album = window.BIRTHDAY_ALBUM_DATA || {
    honoree: "Carito",
    letter: {
      headline: "¡Feliz Cumpleaños, Carito!",
      subtitle: "Un pequeño rincón hecho con todo mi amor para celebrar tu vida.",
      letter_paragraphs: [
        "Hoy celebramos tu vida, tu sonrisa y todos los momentos hermosos que compartimos juntos.",
      ],
      closing_toast: "¡Feliz cumpleaños, mi amor!",
    },
    assets: {},
    items: [],
  };

  const items = Array.isArray(album.items) ? album.items : [];
  let filteredItems = [...items];
  let activeIndex = 0;

  const moodLabels = {
    celebracion: "Celebración",
    risas: "Risas",
    ternura: "Ternura",
    aventura: "Aventura",
    recuerdo: "Recuerdo",
  };

  function encodeAssetPath(path) {
    return encodeURI(path);
  }

  // Hero text & stats
  const heroTitle = document.getElementById("hero-title");
  const heroSubtitle = document.getElementById("hero-subtitle");
  const statPhotos = document.getElementById("stat-photos");
  const statVideos = document.getElementById("stat-videos");

  if (album.letter?.headline && heroTitle) {
    heroTitle.textContent = album.letter.headline;
  }
  if (album.letter?.subtitle && heroSubtitle) {
    heroSubtitle.textContent = album.letter.subtitle;
  }

  const photoItems = items.filter((item) => item.kind === "image");
  const videoItems = items.filter((item) => item.kind === "video");
  if (statPhotos) statPhotos.textContent = String(photoItems.length);
  if (statVideos) statVideos.textContent = String(videoItems.length);

  // Hero Polaroid stack (uses Gemini cover if present + top photos)
  const heroPolaroids = document.getElementById("hero-polaroids");
  if (heroPolaroids) {
    const featured = [];
    if (album.assets?.cover) {
      featured.push({
        rel_path: album.assets.cover,
        caption: `Feliz Cumpleaños, ${album.honoree || "Carito"}`,
      });
    }
    for (const p of photoItems) {
      if (featured.length >= 3) break;
      featured.push({
        rel_path: p.rel_path,
        caption: p.analysis?.title || "Recuerdo contigo",
      });
    }

    featured.forEach((card) => {
      const el = document.createElement("div");
      el.className = "hero-polaroid";
      const img = document.createElement("img");
      img.src = encodeAssetPath(card.rel_path);
      img.alt = card.caption;
      img.loading = "eager";
      const label = document.createElement("span");
      label.textContent = card.caption;
      el.append(img, label);
      el.addEventListener("click", () => {
        document.getElementById("recuerdos")?.scrollIntoView({ behavior: "smooth" });
      });
      heroPolaroids.appendChild(el);
    });
  }

  // Letter & Envelope
  const envelopeToggle = document.getElementById("envelope-toggle");
  const letterPaper = document.getElementById("letter-paper");
  const closeLetterBtn = document.getElementById("close-letter-btn");
  const openLetterCta = document.getElementById("open-letter-cta");
  const letterHeading = document.getElementById("letter-heading");
  const letterBody = document.getElementById("letter-body");
  const letterToast = document.getElementById("letter-toast");
  const audioBox = document.getElementById("audio-dedication-box");
  const audioEl = document.getElementById("dedication-audio");

  if (letterHeading) {
    letterHeading.textContent = `Mi querida ${album.honoree || "Carito"},`;
  }
  if (letterBody && Array.isArray(album.letter?.letter_paragraphs)) {
    letterBody.innerHTML = "";
    album.letter.letter_paragraphs.forEach((paragraph) => {
      const p = document.createElement("p");
      p.textContent = paragraph;
      letterBody.appendChild(p);
    });
  }
  if (letterToast && album.letter?.closing_toast) {
    letterToast.textContent = album.letter.closing_toast;
  }
  if (audioBox && audioEl && album.assets?.audio) {
    audioEl.src = encodeAssetPath(album.assets.audio);
    audioBox.hidden = false;
  }

  function openLetter() {
    if (!envelopeToggle || !letterPaper) return;
    envelopeToggle.hidden = true;
    envelopeToggle.setAttribute("aria-expanded", "true");
    letterPaper.hidden = false;
  }

  function closeLetter() {
    if (!envelopeToggle || !letterPaper) return;
    letterPaper.hidden = true;
    envelopeToggle.hidden = false;
    envelopeToggle.setAttribute("aria-expanded", "false");
  }

  envelopeToggle?.addEventListener("click", () => {
    openLetter();
    launchConfetti(55);
  });
  closeLetterBtn?.addEventListener("click", closeLetter);
  openLetterCta?.addEventListener("click", () => {
    setTimeout(openLetter, 350);
  });

  // Gallery filters (include mood pills when Gemini curation exists)
  const filterBar = document.getElementById("filter-bar");
  const galleryGrid = document.getElementById("gallery-grid");

  if (filterBar && album.curated_with_gemini) {
    const moods = [...new Set(items.map((i) => i.analysis?.mood).filter(Boolean))];
    moods.forEach((mood) => {
      const btn = document.createElement("button");
      btn.className = "filter-btn";
      btn.type = "button";
      btn.dataset.filter = `mood:${mood}`;
      btn.textContent = moodLabels[mood] || mood;
      filterBar.appendChild(btn);
    });
  }

  function renderGallery(filterKey = "all") {
    if (!galleryGrid) return;
    filteredItems = items.filter((item) => {
      if (filterKey === "all") return true;
      if (filterKey === "image" || filterKey === "video") return item.kind === filterKey;
      if (filterKey.startsWith("mood:")) {
        return item.analysis?.mood === filterKey.slice(5);
      }
      return true;
    });

    galleryGrid.innerHTML = "";
    filteredItems.forEach((item, index) => {
      const card = document.createElement("article");
      card.className = "memory-card";
      card.tabIndex = 0;

      const thumb = document.createElement("div");
      thumb.className = "memory-thumb";

      if (item.kind === "video") {
        const video = document.createElement("video");
        video.src = encodeAssetPath(item.rel_path);
        video.muted = true;
        video.playsInline = true;
        video.preload = "metadata";
        thumb.appendChild(video);

        const badge = document.createElement("span");
        badge.className = "video-badge";
        badge.textContent = "▶ Video";
        thumb.appendChild(badge);
      } else {
        const img = document.createElement("img");
        img.src = encodeAssetPath(item.rel_path);
        img.alt = item.analysis?.title || item.filename;
        img.loading = "lazy";
        thumb.appendChild(img);
      }

      const meta = document.createElement("div");
      meta.className = "memory-meta";

      const mood = item.analysis?.mood || "recuerdo";
      const tag = document.createElement("span");
      tag.className = "mood-tag";
      tag.textContent = moodLabels[mood] || mood;

      const title = document.createElement("h3");
      title.textContent = item.analysis?.title || "Recuerdo especial";

      const caption = document.createElement("p");
      caption.textContent = item.analysis?.caption || "";

      meta.append(tag, title, caption);
      card.append(thumb, meta);

      const open = () => openLightbox(index);
      card.addEventListener("click", open);
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          open();
        }
      });

      galleryGrid.appendChild(card);
    });
  }

  filterBar?.addEventListener("click", (event) => {
    const btn = event.target.closest(".filter-btn");
    if (!btn) return;
    filterBar.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    renderGallery(btn.dataset.filter || "all");
  });

  renderGallery("all");

  // Lightbox
  const lightbox = document.getElementById("lightbox");
  const lightboxMedia = document.getElementById("lightbox-media");
  const lightboxBadge = document.getElementById("lightbox-badge");
  const lightboxTitle = document.getElementById("lightbox-title");
  const lightboxCaption = document.getElementById("lightbox-caption");

  function showLightboxItem(index) {
    if (!filteredItems.length || !lightboxMedia) return;
    activeIndex = (index + filteredItems.length) % filteredItems.length;
    const item = filteredItems[activeIndex];

    lightboxMedia.innerHTML = "";
    if (item.kind === "video") {
      const video = document.createElement("video");
      video.src = encodeAssetPath(item.rel_path);
      video.controls = true;
      video.autoplay = true;
      video.playsInline = true;
      lightboxMedia.appendChild(video);
    } else {
      const img = document.createElement("img");
      img.src = encodeAssetPath(item.rel_path);
      img.alt = item.analysis?.title || item.filename;
      lightboxMedia.appendChild(img);
    }

    const mood = item.analysis?.mood || "recuerdo";
    if (lightboxBadge) lightboxBadge.textContent = moodLabels[mood] || mood;
    if (lightboxTitle) lightboxTitle.textContent = item.analysis?.title || "Recuerdo especial";
    if (lightboxCaption) lightboxCaption.textContent = item.analysis?.caption || "";
  }

  function openLightbox(index) {
    if (!lightbox) return;
    showLightboxItem(index);
    lightbox.hidden = false;
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    if (!lightbox || !lightboxMedia) return;
    lightbox.hidden = true;
    lightboxMedia.innerHTML = "";
    document.body.style.overflow = "";
  }

  document.getElementById("lightbox-close")?.addEventListener("click", closeLightbox);
  document.getElementById("lightbox-prev")?.addEventListener("click", () => showLightboxItem(activeIndex - 1));
  document.getElementById("lightbox-next")?.addEventListener("click", () => showLightboxItem(activeIndex + 1));

  lightbox?.addEventListener("click", (event) => {
    if (event.target === lightbox) closeLightbox();
  });

  document.addEventListener("keydown", (event) => {
    if (lightbox?.hidden) return;
    if (event.key === "Escape") closeLightbox();
    if (event.key === "ArrowLeft") showLightboxItem(activeIndex - 1);
    if (event.key === "ArrowRight") showLightboxItem(activeIndex + 1);
  });

  // Touch swipe navigation in lightbox for mobile
  let touchStartX = 0;
  lightbox?.addEventListener(
    "touchstart",
    (event) => {
      if (event.changedTouches.length > 0) {
        touchStartX = event.changedTouches[0].clientX;
      }
    },
    { passive: true }
  );
  lightbox?.addEventListener(
    "touchend",
    (event) => {
      if (lightbox.hidden || event.changedTouches.length === 0) return;
      const deltaX = event.changedTouches[0].clientX - touchStartX;
      if (Math.abs(deltaX) > 45) {
        showLightboxItem(deltaX < 0 ? activeIndex + 1 : activeIndex - 1);
      }
    },
    { passive: true }
  );

  // Birthday cake wish
  const cakeBtn = document.getElementById("cake-btn");
  const candles = document.getElementById("candles");
  const wishMessage = document.getElementById("wish-message");

  cakeBtn?.addEventListener("click", () => {
    const alreadyBlown = candles?.classList.contains("blown");
    if (alreadyBlown) {
      candles?.classList.remove("blown");
      if (wishMessage) wishMessage.textContent = "";
      return;
    }
    candles?.classList.add("blown");
    if (wishMessage) {
      wishMessage.textContent = "¡Deseo enviado al universo! Que todos tus sueños se cumplan, mi amor ✨";
    }
    launchConfetti(120);
  });

  // Scroll reveal
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12 }
  );
  document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));

  // Lightweight Confetti Canvas
  const canvas = document.getElementById("confetti-canvas");
  const ctx = canvas?.getContext("2d");
  const particles = [];
  const colors = ["#a83c57", "#e89ab0", "#d4a373", "#f7cad0", "#ffe5b4"];
  let animating = false;

  function resizeCanvas() {
    if (!canvas) return;
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  window.addEventListener("resize", resizeCanvas);
  resizeCanvas();

  function launchConfetti(count = 80) {
    if (!canvas || !ctx) return;
    for (let i = 0; i < count; i += 1) {
      particles.push({
        x: Math.random() * canvas.width,
        y: -15 - Math.random() * 140,
        size: 5 + Math.random() * 6,
        vx: (Math.random() - 0.5) * 3.5,
        vy: 2.2 + Math.random() * 3.6,
        rot: Math.random() * Math.PI * 2,
        vRot: (Math.random() - 0.5) * 0.18,
        color: colors[i % colors.length],
        alpha: 1,
      });
    }
    if (!animating) {
      animating = true;
      requestAnimationFrame(tickConfetti);
    }
  }

  function tickConfetti() {
    if (!canvas || !ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    for (let i = particles.length - 1; i >= 0; i -= 1) {
      const p = particles[i];
      p.x += p.vx;
      p.y += p.vy;
      p.rot += p.vRot;
      if (p.y > canvas.height * 0.8) {
        p.alpha -= 0.025;
      }

      ctx.save();
      ctx.globalAlpha = Math.max(p.alpha, 0);
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.65);
      ctx.restore();

      if (p.alpha <= 0 || p.y > canvas.height + 30) {
        particles.splice(i, 1);
      }
    }

    if (particles.length > 0) {
      requestAnimationFrame(tickConfetti);
    } else {
      animating = false;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
  }

  document.getElementById("celebrate-btn")?.addEventListener("click", () => launchConfetti(100));
  setTimeout(() => launchConfetti(45), 600);
})();
