(() => {
  "use strict";

  const copy = {
    en: {
      welcomeEyebrow: "YOUR STAY, MADE EASIER", welcomeTo: "Welcome to", welcomeBody: "Ask the concierge a question or send a request to the hotel team.",
      hotelInfoEyebrow: "FOR YOUR COMFORT", hotelInfoTitle: "Hotel information", servicesEyebrow: "HERE TO HELP", servicesTitle: "Guest services",
      conciergeEyebrow: "A LOCAL GUIDE, ANY TIME", conciergeTitle: "AI Concierge", conciergeDescription: "Ask about the hotel or continue your conversation.",
      chatPlaceholder: "Type your message", send: "Send message", close: "Close", requestDetails: "Tell us what you need", sendRequest: "Send request",
      portalUnavailable: "This guest portal is unavailable", portalUnavailableBody: "Please contact the hotel team for help.", footerText: "A more comfortable stay starts here.",
      housekeeping: "Housekeeping", housekeepingDesc: "Ask for towels, cleaning, or another room service.", roomService: "Room service & dining", roomServiceDesc: "Send a food or drink request from the hotel's listed menu.",
      maintenance: "Maintenance", maintenanceDesc: "Tell the hotel team about a room or facility issue.", reception: "Contact reception", receptionDesc: "Send a message to the hotel team.",
      WiFi: "Wi-Fi", Breakfast: "Breakfast", Parking: "Parking", Latecheckout: "Late checkout", room: "Room", sendSuccess: "Your request was sent to the hotel team.",
      sendError: "We could not send that request. Please try again.", chatError: "The concierge could not reply. Please try again.", conciergeUnavailable: "The concierge is not available right now.",
      yourMessage: "You", conciergeReply: "Concierge", teamReply: "Hotel team", loading: "Loading…", serviceSubmitted: "Request sent. The hotel team has been notified.", askConcierge: "Ask concierge to order",
      feedbackEyebrow: "HELP US IMPROVE", feedbackTitle: "Share your feedback", feedbackDescription: "Your comments help us improve your stay.", feedbackRating: "Your rating", feedbackRatingOptional: "Choose a rating (optional)",
      feedbackCategory: "What is your feedback about?", feedbackCategoryOptional: "General experience", feedbackComment: "Your comments (optional)", feedbackPlaceholder: "Tell us about your experience", feedbackSubmit: "Send feedback",
      feedbackSaved: "Thank you. Your feedback has been saved.", feedbackError: "We could not save your feedback. Please try again.",
      categoryHousekeeping: "Housekeeping", categoryMaintenance: "Maintenance", categoryStaff: "Staff", categoryRestaurant: "Restaurant", categoryRoom: "Room", categoryCleanliness: "Cleanliness", categoryFacilities: "Facilities", categoryChatbot: "AI concierge", categoryOther: "Other"
    },
    ar: {
      welcomeEyebrow: "إقامة أكثر سهولة", welcomeTo: "مرحبًا بك في", welcomeBody: "اسأل المساعد أو أرسل طلبًا إلى فريق الفندق.",
      hotelInfoEyebrow: "لراحتك", hotelInfoTitle: "معلومات الفندق", servicesEyebrow: "نحن هنا للمساعدة", servicesTitle: "خدمات النزلاء",
      conciergeEyebrow: "مساعدك المحلي في أي وقت", conciergeTitle: "مساعد الفندق الذكي", conciergeDescription: "اسأل عن الفندق أو تابع محادثتك.",
      chatPlaceholder: "اكتب رسالتك", send: "إرسال الرسالة", close: "إغلاق", requestDetails: "أخبرنا بما تحتاج إليه", sendRequest: "إرسال الطلب",
      portalUnavailable: "بوابة النزلاء غير متاحة", portalUnavailableBody: "يرجى التواصل مع فريق الفندق للمساعدة.", footerText: "إقامة أكثر راحة تبدأ من هنا.",
      housekeeping: "خدمة الغرف", housekeepingDesc: "اطلب مناشف أو تنظيفًا أو خدمة أخرى للغرفة.", roomService: "خدمة الطعام والشراب", roomServiceDesc: "أرسل طلبًا من قائمة الفندق المتاحة.",
      maintenance: "الصيانة", maintenanceDesc: "أخبر فريق الفندق عن مشكلة في الغرفة أو المرافق.", reception: "التواصل مع الاستقبال", receptionDesc: "أرسل رسالة إلى فريق الفندق.",
      WiFi: "الواي فاي", Breakfast: "الإفطار", Parking: "مواقف السيارات", Latecheckout: "تسجيل المغادرة المتأخر", room: "الغرفة", sendSuccess: "أُرسل طلبك إلى فريق الفندق.",
      sendError: "تعذر إرسال الطلب. حاول مرة أخرى.", chatError: "تعذر على المساعد الرد. حاول مرة أخرى.", conciergeUnavailable: "المساعد غير متاح الآن.",
      yourMessage: "أنت", conciergeReply: "المساعد", teamReply: "فريق الفندق", loading: "جارٍ التحميل…", serviceSubmitted: "أُرسل الطلب وتم إبلاغ فريق الفندق.", askConcierge: "اطلب من المساعد",
      feedbackEyebrow: "ساعدنا على التطور", feedbackTitle: "شاركنا رأيك", feedbackDescription: "ملاحظاتك تساعدنا على تحسين إقامتك.", feedbackRating: "تقييمك", feedbackRatingOptional: "اختر تقييمًا (اختياري)",
      feedbackCategory: "ما موضوع ملاحظتك؟", feedbackCategoryOptional: "التجربة بشكل عام", feedbackComment: "تعليقك (اختياري)", feedbackPlaceholder: "أخبرنا عن تجربتك", feedbackSubmit: "إرسال التقييم",
      feedbackSaved: "شكرًا لك. تم حفظ ملاحظاتك.", feedbackError: "تعذر حفظ ملاحظاتك. حاول مرة أخرى.",
      categoryHousekeeping: "خدمة الغرف", categoryMaintenance: "الصيانة", categoryStaff: "الموظفون", categoryRestaurant: "المطعم", categoryRoom: "الغرفة", categoryCleanliness: "النظافة", categoryFacilities: "المرافق", categoryChatbot: "المساعد الذكي", categoryOther: "أخرى"
    }
  };

  let language = localStorage.getItem("guestPortalLanguage") === "ar" ? "ar" : "en";
  let portalToken = "";
  let featureFlags = {};
  const byId = (id) => document.getElementById(id);
  const t = (key) => copy[language][key] || copy.en[key] || key;

  function setLanguage(next) {
    language = next === "ar" ? "ar" : "en";
    localStorage.setItem("guestPortalLanguage", language);
    document.documentElement.lang = language;
    document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-i18n-label]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.i18nLabel)); });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder)); });
    document.querySelectorAll(".language-switch button").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.language === language));
    });
    document.querySelectorAll("#serviceCards .service-card").forEach((card) => {
      card.querySelector("h3").textContent = t(card.dataset.titleKey);
      card.querySelector("p").textContent = t(card.dataset.descriptionKey);
      card.querySelector(".service-action").textContent = t(card.dataset.actionLabelKey);
    });
    document.querySelectorAll("#hotelFacts .fact-card h3").forEach((el) => {
      el.textContent = el.dataset[language];
    });
    const chatInput = byId("chatInput");
    if (chatInput) chatInput.placeholder = t("chatPlaceholder");
  }

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-Guest-Portal-Token": portalToken,
        ...(options.headers || {})
      }
    });
    if (!response.ok) throw new Error(String(response.status));
    return response.status === 204 ? null : response.json();
  }

  function showStatus(node, message, isError = false) {
    node.textContent = message;
    node.dataset.kind = isError ? "error" : "success";
  }

  function renderFacts(facts) {
    const target = byId("hotelFacts");
    target.replaceChildren();
    facts.forEach((fact) => {
      const card = document.createElement("article");
      card.className = "fact-card";
      const heading = document.createElement("h3");
      heading.dataset.en = fact.label_en;
      heading.dataset.ar = fact.label_ar;
      const value = document.createElement("p");
      value.textContent = fact.value;
      card.append(heading, value);
      target.appendChild(card);
    });
    byId("hotelInfoSection").hidden = facts.length === 0;
    setLanguage(language);
  }

  function addServiceCard(key, descriptionKey, icon, category, menu) {
    const card = document.createElement("article");
    card.className = "service-card";
    card.dataset.titleKey = key;
    card.dataset.descriptionKey = descriptionKey;
    const mark = document.createElement("span");
    mark.className = "service-icon";
    mark.setAttribute("aria-hidden", "true");
    mark.textContent = icon;
    const title = document.createElement("h3");
    title.textContent = t(key);
    const desc = document.createElement("p");
    desc.textContent = t(descriptionKey);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button service-action";
    card.dataset.actionLabelKey = category === "ASK_CONCIERGE_FOOD" ? "askConcierge" : "sendRequest";
    button.textContent = t(card.dataset.actionLabelKey);
    button.addEventListener("click", () => {
      if (category === "ASK_CONCIERGE_FOOD") {
        const input = byId("chatInput");
        input.value = language === "ar" ? "أرغب في طلب خدمة الغرف." : "I'd like to order room service.";
        byId("conciergeSection").scrollIntoView({ behavior: "smooth", block: "start" });
        input.focus();
      } else {
        openRequest(category, key);
      }
    });
    card.append(mark, title, desc);
    if (menu && key === "roomService") {
      const menuBlock = document.createElement("details");
      menuBlock.className = "menu-content";
      const summary = document.createElement("summary");
      summary.textContent = language === "ar" ? "عرض قائمة الفندق" : "View hotel menu";
      const content = document.createElement("div");
      content.textContent = menu;
      menuBlock.append(summary, content);
      card.appendChild(menuBlock);
    }
    card.appendChild(button);
    byId("serviceCards").appendChild(card);
  }

  function renderServices(features) {
    featureFlags = features;
    const grid = byId("serviceCards");
    grid.replaceChildren();
    if (features.housekeeping) addServiceCard("housekeeping", "housekeepingDesc", "✦", "HOUSEKEEPING");
    if (features.room_service) addServiceCard("roomService", "roomServiceDesc", "⌂", "ASK_CONCIERGE_FOOD", features.menu);
    if (features.maintenance) addServiceCard("maintenance", "maintenanceDesc", "⌁", "MAINTENANCE");
    if (features.reception) addServiceCard("reception", "receptionDesc", "◌", "OTHER");
    byId("servicesSection").hidden = grid.childElementCount === 0;
    byId("conciergeSection").hidden = !features.concierge;
    setLanguage(language);
  }

  function openRequest(category, titleKey) {
    const form = byId("serviceRequestForm");
    form.dataset.category = category;
    byId("requestTitle").textContent = t(titleKey);
    byId("requestDescription").value = "";
    byId("requestStatus").textContent = "";
    form.hidden = false;
    form.scrollIntoView({ behavior: "smooth", block: "center" });
    byId("requestDescription").focus();
  }

  function appendMessage(sender, text) {
    const list = byId("chatMessages");
    list.querySelector(".chat-empty")?.remove();
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${sender}`;
    const label = document.createElement("strong");
    label.textContent = `${t(sender === "guest" ? "yourMessage" : sender === "staff" ? "teamReply" : "conciergeReply")}: `;
    const content = document.createElement("span");
    content.textContent = text;
    bubble.append(label, content);
    list.appendChild(bubble);
    list.scrollTop = list.scrollHeight;
  }

  async function refreshMessages() {
    if (!featureFlags.concierge) return;
    try {
      const data = await api("/api/guest-portal/messages", { method: "GET", headers: { "Content-Type": "application/json" } });
      const list = byId("chatMessages");
      list.replaceChildren();
      (data.messages || []).forEach((item) => appendMessage(item.sender, item.text));
      if (!data.messages?.length) {
        const empty = document.createElement("p");
        empty.className = "chat-empty";
        empty.textContent = language === "ar" ? "ابدأ محادثتك بسؤال عن إقامتك." : "Start with a question about your stay.";
        list.appendChild(empty);
      }
    } catch (_) { /* A transient refresh failure should not erase the current screen. */ }
  }

  async function start() {
    portalToken = window.location.hash.slice(1) || sessionStorage.getItem("guestPortalToken") || "";
    if (portalToken.length < 32 || portalToken.length > 128) {
      sessionStorage.removeItem("guestPortalToken");
      byId("portalError").hidden = false;
      return;
    }
    sessionStorage.setItem("guestPortalToken", portalToken);
    window.history.replaceState(null, "", window.location.pathname);
    setLanguage(language);
    try {
      const data = await api("/api/guest-portal/bootstrap", { method: "GET", headers: { "Content-Type": "application/json" } });
      byId("hotelName").textContent = data.hotel.name;
      if (data.room) {
        const badge = byId("roomBadge");
        badge.textContent = `${t("room")} ${data.room}`;
        badge.hidden = false;
      }
      renderFacts(data.facts || []);
      renderServices(data.features || {});
      await refreshMessages();
      if (data.features?.concierge) window.setInterval(refreshMessages, 12000);
    } catch (_) {
      sessionStorage.removeItem("guestPortalToken");
      byId("welcomeTitle").closest(".welcome-card").hidden = true;
      byId("portalError").hidden = false;
    }
  }

  document.querySelectorAll(".language-switch button").forEach((button) => {
    button.addEventListener("click", () => setLanguage(button.dataset.language));
  });
  byId("closeRequest").addEventListener("click", () => { byId("serviceRequestForm").hidden = true; });
  byId("serviceRequestForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const status = byId("requestStatus");
    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
    try {
      await api("/api/guest-portal/requests", {
        method: "POST",
        body: JSON.stringify({ category: form.dataset.category, description: byId("requestDescription").value.trim() })
      });
      showStatus(status, t("serviceSubmitted"));
      byId("requestDescription").value = "";
    } catch (_) { showStatus(status, t("sendError"), true); }
    finally { button.disabled = false; }
  });
  byId("feedbackForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const status = byId("feedbackStatus");
    const button = form.querySelector("button[type=submit]");
    const ratingValue = byId("feedbackRating").value;
    const comment = byId("feedbackText").value;
    if (!ratingValue && !comment.trim()) {
      showStatus(status, t("feedbackError"), true);
      return;
    }
    button.disabled = true;
    try {
      await api("/api/guest-portal/feedback", {
        method: "POST",
        body: JSON.stringify({
          rating: ratingValue ? Number(ratingValue) : null,
          text: comment.trim() || null,
          category: byId("feedbackCategory").value || null,
          language
        })
      });
      showStatus(status, t("feedbackSaved"));
      byId("feedbackRating").value = "";
      byId("feedbackCategory").value = "";
      byId("feedbackText").value = "";
    } catch (_) {
      showStatus(status, t("feedbackError"), true);
    } finally {
      button.disabled = false;
    }
  });
  byId("chatForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = byId("chatInput");
    const text = input.value.trim();
    if (!text) return;
    const status = byId("chatStatus");
    const button = event.currentTarget.querySelector("button[type=submit]");
    input.value = "";
    appendMessage("guest", text);
    button.disabled = true;
    try {
      const data = await api("/api/guest-portal/messages", { method: "POST", body: JSON.stringify({ message: text }) });
      appendMessage("bot", data.reply);
      status.textContent = "";
    } catch (_) {
      showStatus(status, t("chatError"), true);
    } finally { button.disabled = false; input.focus(); }
  });

  start();
})();
