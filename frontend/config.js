// Where the TrustChain backend (Render) lives.
// - Opened from Render itself or from localhost: use the same server ("").
// - Opened from Vercel (or anywhere else): call the Render backend below.
// After your first Render deploy, replace the URL below with your real Render URL if it is different.
(function () {
  var RENDER_BACKEND = "https://trustchain-ai-12pg.onrender.com";
  var h = location.hostname;
  var sameServer = h === "localhost" || h === "127.0.0.1" || h.endsWith(".onrender.com");
  window.TRUSTCHAIN_API = sameServer ? "" : RENDER_BACKEND;
})();
