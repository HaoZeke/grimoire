// Antics outbound link helper
(function (document) {
    window.antics = window.antics || { event: function () {} };
    document.addEventListener('click', function (e) {
        var a = e.target && e.target.closest ? e.target.closest('a') : null;
        if (a && a.hostname !== location.hostname) {
            antics.event('Outbound Link', { url: a.href });
        }
    });
}(document));
