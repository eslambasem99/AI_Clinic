(() => {
  "use strict";

  const API_BASE = typeof window.NANOVATE_API_BASE === "string"
    ? window.NANOVATE_API_BASE.replace(/\/$/, "")
    : "";
  const INTERACTION_IDS_KEY = "nanovate-clinic:interaction-ids";
  const form = document.querySelector("#chat-form");
  const input = document.querySelector("#message");
  const messages = document.querySelector("#messages");
  const status = document.querySelector("#status");
  const sendButton = document.querySelector("#send");

  if (!form || !input || !messages || !status || !sendButton) {
    return;
  }

  appendMessage(
    "agent",
    "أهلًا بك في مساعد العيادة الذكي. أقدر أساعدك في معرفة المواعيد والخدمات وحجز أو متابعة موعدك."
  );

  function getInteractionIds() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(INTERACTION_IDS_KEY) || "{}");
      return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
    } catch (_error) {
      return {};
    }
  }

  function saveInteractionIds(value) {
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      return;
    }
    try {
      window.localStorage.setItem(INTERACTION_IDS_KEY, JSON.stringify(value));
    } catch (_error) {
      // Storage is optional: the current request can still complete in private mode.
    }
  }

  function parseInteractionIds(value) {
    if (value && typeof value === "object" && !Array.isArray(value)) {
      return value;
    }
    if (typeof value !== "string") {
      return null;
    }
    try {
      const parsed = JSON.parse(value);
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : null;
    } catch (_error) {
      return null;
    }
  }

  function setStatus(text, state = "ready") {
    status.textContent = text;
    status.dataset.state = state;
  }

  function scrollMessagesToEnd() {
    messages.scrollTop = messages.scrollHeight;
  }

  function nowLabel() {
    return new Intl.DateTimeFormat("ar-EG", {
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date());
  }

  function userAvatar() {
    const avatar = document.createElement("span");
    avatar.className = "nv-niva-message-item__avatar";
    avatar.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="7" r="4" stroke="currentColor" stroke-width="2"/></svg>';
    return avatar;
  }

  function agentAvatar() {
    const avatar = document.createElement("span");
    avatar.className = "nv-niva-message-item__avatar";
    const image = document.createElement("img");
    image.src = "/ui/assets/clinic-agent.svg";
    image.alt = "مساعد العيادة";
    avatar.appendChild(image);
    return avatar;
  }

  function toEnglishDigits(value) {
    return String(value).replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
  }

  function extractAppointmentId(content) {
    const text = String(content || "");
    const patterns = [
      /رقم\s*(?:الحجز|الموعد)[^0-9٠-٩]{0,24}([0-9٠-٩]+)/iu,
      /(?:appointment|booking)\s*(?:id)?\s*[:#=-]?\s*(\d+)/i,
      /\bID\s*[:#=-]\s*(\d+)\b/i,
    ];
    for (const pattern of patterns) {
      const match = text.match(pattern);
      if (!match) continue;
      const id = Number.parseInt(toEnglishDigits(match[1]), 10);
      if (Number.isInteger(id) && id > 0) return id;
    }
    return null;
  }

  function appendMessage(role, content, options = {}) {
    const item = document.createElement("article");
    item.className = "nv-niva-message-item";
    if (role === "user") item.classList.add("nv-niva-message-item--user");
    if (options.error) item.classList.add("nv-niva-message-item--error");

    const contentWrap = document.createElement("div");
    contentWrap.className = "nv-niva-message-item__content";

    const meta = document.createElement("div");
    meta.className = "nv-niva-message-item__meta";
    const name = document.createElement("span");
    name.className = "nv-niva-message-item__name";
    name.textContent = role === "user" ? "أنت" : "مساعد العيادة";
    const time = document.createElement("span");
    time.className = "nv-niva-message-item__time";
    time.textContent = nowLabel();
    meta.append(name, time);

    const bubble = document.createElement("div");
    bubble.className = "nv-niva-message-item__bubble";
    bubble.dir = "auto";
    bubble.textContent = String(content || "");
    contentWrap.append(meta, bubble);

    if (role === "agent") {
      const appointmentId = options.appointmentId || extractAppointmentId(content);
      if (appointmentId) {
        contentWrap.append(createAppointmentControls(appointmentId));
      }
    }

    const avatar = role === "user" ? userAvatar() : agentAvatar();
    if (role === "user") {
      item.append(contentWrap, avatar);
    } else {
      item.append(avatar, contentWrap);
    }
    messages.appendChild(item);
    scrollMessagesToEnd();
    return item;
  }

  function createAppointmentControls(appointmentId) {
    const card = document.createElement("section");
    card.className = "nv-appointment-actions";
    card.dataset.appointmentId = String(appointmentId);

    const title = document.createElement("p");
    title.className = "nv-appointment-actions__title";
    title.textContent = `إدارة الموعد رقم ${appointmentId}`;

    const buttons = document.createElement("div");
    buttons.className = "nv-appointment-actions__buttons";

    const confirm = createActionButton("confirm", "تأكيد الموعد");
    const reschedule = createActionButton("reschedule", "تغيير الموعد");
    const cancel = createActionButton("cancel", "إلغاء الموعد");
    buttons.append(confirm, reschedule, cancel);

    const rescheduleForm = document.createElement("form");
    rescheduleForm.className = "nv-reschedule-form";
    rescheduleForm.hidden = true;
    const dateInput = document.createElement("input");
    dateInput.type = "datetime-local";
    dateInput.name = "preferred_date_time";
    dateInput.required = true;
    dateInput.min = toDateTimeLocal(new Date());
    dateInput.setAttribute("aria-label", "اختر الموعد الجديد");
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.textContent = "حفظ التغيير";
    rescheduleForm.append(dateInput, submit);

    const result = document.createElement("p");
    result.className = "nv-appointment-actions__result";
    result.hidden = true;

    confirm.addEventListener("click", () => runAppointmentAction(card, "confirm", appointmentId, result));
    cancel.addEventListener("click", () => runAppointmentAction(card, "cancel", appointmentId, result));
    reschedule.addEventListener("click", () => {
      rescheduleForm.hidden = !rescheduleForm.hidden;
      if (!rescheduleForm.hidden) dateInput.focus();
    });
    rescheduleForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!dateInput.value) return;
      runAppointmentAction(card, "reschedule", appointmentId, result, dateInput.value);
    });

    card.append(title, buttons, rescheduleForm, result);
    return card;
  }

  function createActionButton(action, label) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.action = action;
    button.textContent = label;
    return button;
  }

  function toDateTimeLocal(date) {
    const offset = date.getTimezoneOffset() * 60_000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
  }

  function actionText(action, payload, appointmentId) {
    const labels = {
      confirm: "تم تأكيد الموعد بنجاح.",
      cancel: "تم إلغاء الموعد بنجاح.",
      reschedule: "تم تعديل الموعد بنجاح.",
    };
    let text = `${labels[action]} رقم الحجز: ${appointmentId}.`;
    if (payload && payload.preferred_date_time) {
      const date = new Date(payload.preferred_date_time);
      if (!Number.isNaN(date.getTime())) {
        text += ` الموعد: ${new Intl.DateTimeFormat("ar-EG", { dateStyle: "medium", timeStyle: "short" }).format(date)}.`;
      }
    }
    return text;
  }

  async function runAppointmentAction(card, action, appointmentId, result, preferredDateTime) {
    const actionButtons = Array.from(card.querySelectorAll("button"));
    actionButtons.forEach((button) => { button.disabled = true; });
    result.hidden = false;
    result.textContent = "جارٍ تنفيذ الطلب...";
    setStatus("جارٍ تحديث الموعد", "busy");

    try {
      const params = preferredDateTime ? `?${new URLSearchParams({ preferred_date_time: preferredDateTime })}` : "";
      const response = await fetch(`${API_BASE}/api/v1/appointments/${appointmentId}/${action}${params}`, {
        method: "POST",
        headers: { Accept: "application/json" },
      });
      const payload = await readJson(response);
      if (!response.ok) throw new Error(getErrorMessage(payload, "تعذر تحديث الموعد."));
      result.textContent = actionText(action, payload, appointmentId);
      setStatus("جاهز للمساعدة", "ready");

      if (action === "confirm" || action === "cancel") {
        card.querySelector(".nv-appointment-actions__buttons").hidden = true;
        card.querySelector(".nv-reschedule-form").hidden = true;
      } else {
        card.querySelector(".nv-reschedule-form").hidden = true;
        actionButtons.forEach((button) => { button.disabled = false; });
      }
    } catch (error) {
      result.textContent = error instanceof Error ? error.message : "تعذر تحديث الموعد.";
      result.style.color = "#fecaca";
      actionButtons.forEach((button) => { button.disabled = false; });
      setStatus("تعذر الاتصال بالخدمة", "error");
    }
  }

  function addTypingIndicator() {
    const typing = document.createElement("div");
    typing.id = "typing";
    typing.className = "nv-niva-typing";
    typing.setAttribute("aria-label", "المساعد يكتب الآن");
    typing.innerHTML = "<span></span><span></span><span></span>";
    messages.appendChild(typing);
    scrollMessagesToEnd();
  }

  function removeTypingIndicator() {
    document.querySelector("#typing")?.remove();
  }

  async function readJson(response) {
    const body = await response.text();
    if (!body) return {};
    try { return JSON.parse(body); } catch (_error) { return { detail: body }; }
  }

  function getErrorMessage(payload, fallback) {
    if (payload && typeof payload.detail === "string") return payload.detail;
    if (payload && typeof payload.error === "string") return payload.error;
    return fallback;
  }

  async function sendMessage(text) {
    const params = new URLSearchParams({ message: text });
    const interactionIds = getInteractionIds();
    if (Object.keys(interactionIds).length) {
      params.set("interaction_ids", JSON.stringify(interactionIds));
    }

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 45_000);
    try {
    const response = await fetch(`${API_BASE}/api/v1/send_message?${params.toString()}`, {
      method: "POST",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    const payload = await readJson(response);
    if (!response.ok) throw new Error(getErrorMessage(payload, "تعذر إرسال الرسالة."));
    const nextIds = parseInteractionIds(payload.interaction_ids);
    if (nextIds) saveInteractionIds(nextIds);
    if (typeof payload.response !== "string") throw new Error("وصل رد غير صالح من مساعد العيادة.");
    return payload.response;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function resizeInput() {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 110)}px`;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || sendButton.disabled) return;

    appendMessage("user", text);
    input.value = "";
    resizeInput();
    sendButton.disabled = true;
    setStatus("جارٍ التفكير", "busy");
    addTypingIndicator();

    try {
      const reply = await sendMessage(text);
      removeTypingIndicator();
      appendMessage("agent", reply);
      setStatus("جاهز للمساعدة", "ready");
    } catch (error) {
      removeTypingIndicator();
      appendMessage("agent", error instanceof Error ? error.message : "حدث خطأ غير متوقع.", { error: true });
      setStatus("تعذر الاتصال بالخدمة", "error");
    } finally {
      sendButton.disabled = false;
      input.focus();
    }
  });

  input.addEventListener("input", resizeInput);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
})();
