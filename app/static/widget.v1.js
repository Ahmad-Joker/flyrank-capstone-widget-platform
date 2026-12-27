(function () {
  var script = document.currentScript;
  var apiBase = new URL(script.src).origin;
  var widgetId = new URL(script.src).searchParams.get("id");
  if (!widgetId) return;

  fetch(apiBase + "/public/widgets/" + encodeURIComponent(widgetId) + "/config")
    .then(function (res) {
      if (!res.ok) throw new Error("Widget config failed");
      return res.json();
    })
    .then(function (config) {
      var root = document.createElement("div");
      root.style.border = "1px solid #ddd";
      root.style.padding = "16px";
      root.style.maxWidth = "360px";
      root.style.fontFamily = "Arial, sans-serif";

      var title = document.createElement("h3");
      title.textContent = config.title;
      root.appendChild(title);

      if (config.description) {
        var desc = document.createElement("p");
        desc.textContent = config.description;
        root.appendChild(desc);
      }

      var form = document.createElement("form");
      config.fields.forEach(function (field) {
        var label = document.createElement("label");
        label.textContent = field.label;
        label.style.display = "block";
        label.style.marginTop = "10px";
        var input = field.type === "textarea" ? document.createElement("textarea") : document.createElement("input");
        if (field.type !== "textarea") input.type = field.type;
        input.name = field.name;
        input.required = field.required;
        input.style.width = "100%";
        input.style.boxSizing = "border-box";
        label.appendChild(input);
        form.appendChild(label);
      });

      var honeypot = document.createElement("input");
      honeypot.name = "website_url";
      honeypot.tabIndex = -1;
      honeypot.autocomplete = "off";
      honeypot.style.position = "absolute";
      honeypot.style.left = "-10000px";
      form.appendChild(honeypot);

      var button = document.createElement("button");
      button.type = "submit";
      button.textContent = config.button_text;
      button.style.marginTop = "12px";
      form.appendChild(button);

      var message = document.createElement("p");
      form.appendChild(message);

      // One Idempotency-Key per lead, not per click: a double-click or a resubmit after a
      // network error reuses the key, so the API stores the lead once. A new key is only
      // created after the server confirms the lead was received.
      var pendingKey = null;
      var inFlight = false;
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        if (inFlight) return;
        inFlight = true;
        button.disabled = true;
        if (!pendingKey) pendingKey = crypto.randomUUID();
        var payload = {};
        new FormData(form).forEach(function (value, key) {
          payload[key] = String(value);
        });
        fetch(apiBase + "/public/widgets/" + encodeURIComponent(widgetId) + "/submissions", {
          method: "POST",
          headers: { "Content-Type": "application/json", "Idempotency-Key": pendingKey },
          body: JSON.stringify({ payload: payload })
        })
          .then(function (res) {
            if (!res.ok) throw new Error("Submission failed");
            pendingKey = null;
            form.reset();
            message.textContent = "Thanks. Your information was received.";
          })
          .catch(function () {
            message.textContent = "Sorry, something went wrong. Please try again.";
          })
          .finally(function () {
            inFlight = false;
            button.disabled = false;
          });
      });

      root.appendChild(form);
      script.parentNode.insertBefore(root, script.nextSibling);
    });
})();

