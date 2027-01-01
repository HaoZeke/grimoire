(function () {
  "use strict";
  window.antics = window.antics || { event: function () {} };
  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a") : null;
    if (a && a.hostname && a.hostname !== location.hostname) {
      window.antics.event("Outbound Link", { url: a.href });
    }
  });

  if (typeof navigator !== "undefined" && navigator.modelContext && typeof navigator.modelContext.registerTool === "function") {
    var reg = function (tool) {
      try {
        navigator.modelContext.registerTool(tool);
      } catch (_) {}
    };
    reg({
      name: "get_grimoire_overview",
      description: "Return Grimoire historical archive overview and index URLs.",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: async function () {
        return {
          name: "Grimoire",
          url: "https://grimoire.science/",
          index: "https://grimoire.science/llms.txt",
          currentBlog: "https://rgoswami.me/",
          repository: "https://github.com/HaoZeke/grimoire"
        };
      }
    });
    reg({
      name: "get_grimoire_index",
      description: "Fetch the Grimoire Markdown index.",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: async function () {
        var r = await fetch("/llms.txt");
        return await r.text();
      }
    });
  }
})();
