/* MalikaEvent: menu mobile, cetak E-Ticket, + animasi 2D jaringan acara & tiket di header (CSP-safe). */
(function () {
  "use strict";

  var btn = document.getElementById("ev-menu-btn");
  var nav = document.getElementById("ev-nav");
  if (btn && nav) {
    btn.addEventListener("click", function () {
      var buka = nav.classList.toggle("terbuka");
      btn.setAttribute("aria-expanded", buka ? "true" : "false");
    });
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-cetak-tiket]")) {
      window.print();
    }
  });

  var diam = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function pasangKanvas(wadah) {
    var cv = wadah.querySelector("canvas.ev-kanvas");
    if (!cv || !cv.getContext) return;
    var ctx = cv.getContext("2d");
    var hero = wadah.classList.contains("ev-hero");
    var W = 0, H = 0, titik = [], kupon = [], terlihat = true, jalan = false, waktu = 0;
    var mouse = { x: -9999, y: -9999, tx: 0, ty: 0, px: 0, py: 0 };

    function buatEntitas() {
      var jumlah = Math.max(18, Math.min(hero ? 48 : 26, Math.round((W * H) / (hero ? 20000 : 22000))));
      titik = [];
      for (var i = 0; i < jumlah; i++) {
        var pembicara = Math.random() < 0.24;
        titik.push({
          x: Math.random() * W,
          y: Math.random() * H,
          vx: (Math.random() - 0.5) * (hero ? 0.34 : 0.22),
          vy: (Math.random() - 0.5) * (hero ? 0.34 : 0.22),
          r: pembicara ? 3.1 : 1.7,
          sorot: pembicara,
          fase: Math.random() * Math.PI * 2
        });
      }
      kupon = [];
      var jmlKupon = hero ? 7 : 4;
      for (var k = 0; k < jmlKupon; k++) {
        kupon.push({
          x: Math.random() * W,
          y: Math.random() * H,
          vy: -(0.18 + Math.random() * 0.25),
          vx: (Math.random() - 0.5) * 0.14,
          sudut: (Math.random() - 0.5) * 0.4,
          vs: (Math.random() - 0.5) * 0.005,
          ukuran: hero ? 16 : 13
        });
      }
    }

    function ukur() {
      var dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      W = wadah.clientWidth;
      H = wadah.clientHeight;
      cv.width = Math.round(W * dpr);
      cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buatEntitas();
      if (diam) gambar();
    }

    function gambarTiketMini(k) {
      ctx.save();
      ctx.translate(k.x, k.y);
      ctx.rotate(k.sudut);
      var w = k.ukuran * 1.45;
      var h = k.ukuran;
      ctx.fillStyle = "rgba(222, 235, 255, 0.09)";
      ctx.strokeStyle = "rgba(179, 212, 255, 0.26)";
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.rect(-w / 2, -h / 2, w, h);
      ctx.fill();
      ctx.stroke();
      // Garis sobekan tiket & blok QR mini
      ctx.beginPath();
      ctx.moveTo(w * 0.14, -h / 2);
      ctx.lineTo(w * 0.14, h / 2);
      ctx.stroke();
      ctx.fillStyle = "rgba(222, 235, 255, 0.25)";
      ctx.fillRect(-w * 0.34, -h * 0.25, h * 0.5, h * 0.5);
      ctx.restore();
    }

    function gambar() {
      waktu += 1;
      mouse.px += (mouse.tx - mouse.px) * 0.05;
      mouse.py += (mouse.ty - mouse.py) * 0.05;
      ctx.clearRect(0, 0, W, H);

      var ox = -mouse.px * (hero ? 16 : 8);
      var oy = -mouse.py * (hero ? 12 : 6);
      var jarakMaks = hero ? 165 : 135;

      // 1. Kartu tiket QR mengapung lembut
      for (var k = 0; k < kupon.length; k++) {
        var kp = kupon[k];
        if (!diam) {
          kp.x += kp.vx;
          kp.y += kp.vy;
          kp.sudut += kp.vs;
          if (kp.y < -30) { kp.y = H + 30; kp.x = Math.random() * W; }
          if (kp.x < -30) kp.x = W + 30;
          if (kp.x > W + 30) kp.x = -30;
        }
        gambarTiketMini(kp);
      }

      // 2. Jaringan peserta & sesi acara
      for (var i = 0; i < titik.length; i++) {
        var p = titik[i];
        if (!diam) {
          p.x += p.vx;
          p.y += p.vy;
          p.fase += 0.03;
          if (p.x < -20) p.x = W + 20;
          if (p.x > W + 20) p.x = -20;
          if (p.y < -20) p.y = H + 20;
          if (p.y > H + 20) p.y = -20;
        }
      }

      ctx.lineWidth = 1;
      for (var a = 0; a < titik.length; a++) {
        var pa = titik[a];
        var ax = pa.x + ox, ay = pa.y + oy;
        for (var b = a + 1; b < titik.length; b++) {
          var pb = titik[b];
          var bx = pb.x + ox, by = pb.y + oy;
          var d = Math.hypot(ax - bx, ay - by);
          if (d < jarakMaks) {
            var op = (1 - d / jarakMaks) * (hero ? 0.28 : 0.2);
            ctx.strokeStyle = "rgba(179, 212, 255, " + op.toFixed(3) + ")";
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(bx, by);
            ctx.stroke();
          }
        }
        if (mouse.x > 0) {
          var dm = Math.hypot(ax - mouse.x, ay - mouse.y);
          if (dm < 175) {
            var opm = (1 - dm / 175) * 0.45;
            ctx.strokeStyle = "rgba(222, 235, 255, " + opm.toFixed(3) + ")";
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(mouse.x, mouse.y);
            ctx.stroke();
          }
        }
      }

      for (var n = 0; n < titik.length; n++) {
        var t = titik[n];
        var tx = t.x + ox, ty = t.y + oy;
        if (t.sorot) {
          var denyut = 5 + Math.sin(t.fase) * 2;
          ctx.strokeStyle = "rgba(179, 212, 255, 0.35)";
          ctx.beginPath();
          ctx.arc(tx, ty, denyut, 0, Math.PI * 2);
          ctx.stroke();
        }
        ctx.fillStyle = t.sorot ? "rgba(255, 255, 255, 0.85)" : "rgba(179, 212, 255, 0.55)";
        ctx.beginPath();
        ctx.arc(tx, ty, t.r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (jalan) requestAnimationFrame(gambar);
    }

    function mulai() {
      if (diam || jalan || !terlihat || document.hidden) return;
      jalan = true;
      requestAnimationFrame(gambar);
    }
    function berhenti() { jalan = false; }

    wadah.addEventListener("pointermove", function (e) {
      var r = wadah.getBoundingClientRect();
      mouse.x = e.clientX - r.left;
      mouse.y = e.clientY - r.top;
      mouse.tx = (mouse.x / r.width) * 2 - 1;
      mouse.ty = (mouse.y / r.height) * 2 - 1;
    });
    wadah.addEventListener("pointerleave", function () {
      mouse.x = -9999;
      mouse.y = -9999;
      mouse.tx = 0;
      mouse.ty = 0;
    });

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        terlihat = entries[0].isIntersecting;
        if (terlihat) mulai(); else berhenti();
      }).observe(wadah);
    }
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) berhenti(); else mulai();
    });
    var jeda;
    window.addEventListener("resize", function () {
      clearTimeout(jeda);
      jeda = setTimeout(ukur, 150);
    });

    ukur();
    mulai();
  }

  document.querySelectorAll(".ev-hero, .ev-kepala").forEach(pasangKanvas);
})();
