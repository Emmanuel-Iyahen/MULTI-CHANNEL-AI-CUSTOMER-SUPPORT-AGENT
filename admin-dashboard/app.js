(function () {
  "use strict";

  // Keep requests same-origin by default. To point the standalone dashboard at
  // another API, open it with: ?api=http://localhost:8000
  const queryApi = new URLSearchParams(window.location.search).get("api");
  const API_BASE = (queryApi || "").replace(/\/$/, "");

  const elements = {
    list: document.querySelector("#ticketList"),
    loading: document.querySelector("#loadingState"),
    empty: document.querySelector("#emptyState"),
    error: document.querySelector("#errorState"),
    errorMessage: document.querySelector("#errorMessage"),
    notice: document.querySelector("#notice"),
    refresh: document.querySelector("#refreshButton"),
    retry: document.querySelector("#retryButton"),
    openCount: document.querySelector("#openCount"),
    resolvedCount: document.querySelector("#resolvedCount"),
    totalCount: document.querySelector("#totalCount"),
    navOpenCount: document.querySelector("#navOpenCount"),
    filters: [...document.querySelectorAll(".filter")],
    dialog: document.querySelector("#resolveDialog"),
    dialogConversationId: document.querySelector("#dialogConversationId"),
    confirmResolve: document.querySelector("#confirmResolveButton")
  };

  Object.assign(elements, {
    conversationList: document.querySelector("#conversationList"),
    conversationThread: document.querySelector("#conversationThread"),
    conversationLoading: document.querySelector("#conversationLoading"),
    conversationEmpty: document.querySelector("#conversationEmpty"),
    refreshConversations: document.querySelector("#refreshConversationsButton")
  });

  const state = { tickets: [], filter: "open", pendingConversationId: null, conversations: [], selectedConversationId: null };

  function escapeHtml(value) {
    const node = document.createElement("div");
    node.textContent = value == null ? "" : String(value);
    return node.innerHTML;
  }

  function formatDate(value) {
    if (!value) return "Date unavailable";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Date unavailable";
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short"
    }).format(date);
  }

  function conversationId(ticket) {
    // The current API model serializes this field with a capital C.
    return ticket.Conversation_id ?? ticket.conversation_id;
  }

  function channelLabel(platform) {
    const labels = { web: "Web chat", whatsapp: "WhatsApp", telegram: "Telegram" };
    return labels[String(platform || "").toLowerCase()] || "Unknown channel";
  }

  function channelAvatar(platform) {
    const channel = String(platform || "unknown").toLowerCase();
    const labels = { whatsapp: "W", telegram: "T", web: "●" };
    return { channel, label: labels[channel] || "?" };
  }

  function setView(name) {
    elements.loading.hidden = name !== "loading";
    elements.empty.hidden = name !== "empty";
    elements.error.hidden = name !== "error";
    elements.list.hidden = name !== "list";
  }

  function showNotice(message, isError = false) {
    elements.notice.textContent = message;
    elements.notice.classList.toggle("error", isError);
    elements.notice.hidden = false;
    window.setTimeout(() => { elements.notice.hidden = true; }, 5000);
  }

  function updateCounts() {
    const open = state.tickets.filter((ticket) => ticket.status === "open").length;
    const resolved = state.tickets.filter((ticket) => ticket.status === "resolved").length;
    elements.openCount.textContent = open;
    elements.resolvedCount.textContent = resolved;
    elements.totalCount.textContent = state.tickets.length;
    elements.navOpenCount.textContent = open;
  }

  function renderTickets() {
    const tickets = state.filter === "all"
      ? state.tickets
      : state.tickets.filter((ticket) => ticket.status === state.filter);

    updateCounts();
    if (!tickets.length) {
      elements.list.replaceChildren();
      setView("empty");
      return;
    }

    elements.list.innerHTML = tickets.map((ticket) => {
      const id = conversationId(ticket);
      const isOpen = ticket.status === "open";
      return `
        <article class="ticket">
          <div class="ticket-main">
            <div class="ticket-meta">
              <span class="ticket-number">Ticket #${escapeHtml(ticket.id)}</span>
              <span class="channel channel-${escapeHtml(ticket.platform || "unknown")}">${escapeHtml(channelLabel(ticket.platform))}</span>
              <span class="meta-divider">•</span>
              <span>Conversation #${escapeHtml(id)}</span>
              <span class="meta-divider">•</span>
              <time datetime="${escapeHtml(ticket.created_at || "")}">${escapeHtml(formatDate(ticket.created_at))}</time>
              <span class="badge ${isOpen ? "open" : "resolved"}">${escapeHtml(ticket.status || "unknown")}</span>
            </div>
            <p class="ticket-question">${escapeHtml(ticket.question || "No customer question was recorded.")}</p>
            <p class="ticket-reason"><span>Escalation reason:</span> ${escapeHtml(ticket.reason || "No reason provided")}</p>
          </div>
          <div class="ticket-action">
            ${isOpen
              ? `<button class="button primary resolve-button" type="button" data-conversation-id="${escapeHtml(id)}">Resolve &amp; resume AI</button>`
              : `<span class="resolved-label">Resolved ${ticket.resolved_at ? escapeHtml(formatDate(ticket.resolved_at)) : ""}</span>`}
          </div>
        </article>`;
    }).join("");
    setView("list");
  }

  async function loadTickets() {
    setView("loading");
    elements.refresh.classList.add("loading");
    elements.refresh.disabled = true;

    try {
      const response = await fetch(`${API_BASE}/admin/tickets`, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error(`The server returned ${response.status}.`);
      const tickets = await response.json();
      if (!Array.isArray(tickets)) throw new Error("The server returned an unexpected response.");
      state.tickets = tickets;
      renderTickets();
    } catch (error) {
      elements.errorMessage.textContent = error.message || "Check that the API is running and try again.";
      setView("error");
    } finally {
      elements.refresh.classList.remove("loading");
      elements.refresh.disabled = false;
    }
  }

  function openResolveDialog(id) {
    state.pendingConversationId = id;
    elements.dialogConversationId.textContent = `#${id}`;
    elements.dialog.showModal();
  }

  async function resolveConversation(event) {
    event.preventDefault();
    const id = state.pendingConversationId;
    if (id == null) return;

    elements.confirmResolve.disabled = true;
    elements.confirmResolve.textContent = "Resolving…";
    try {
      const response = await fetch(`${API_BASE}/conversation/${encodeURIComponent(id)}/resume`, {
        method: "POST",
        headers: { Accept: "application/json" }
      });
      if (!response.ok) {
        let message = `The server returned ${response.status}.`;
        try { message = (await response.json()).detail || message; } catch (_) { /* use fallback */ }
        throw new Error(message);
      }
      elements.dialog.close();
      showNotice(`Conversation #${id} is back with the AI agent.`);
      await loadTickets();
    } catch (error) {
      elements.dialog.close();
      showNotice(error.message || "The conversation could not be resumed.", true);
    } finally {
      state.pendingConversationId = null;
      elements.confirmResolve.disabled = false;
      elements.confirmResolve.textContent = "Resolve & resume AI";
    }
  }

  function messageRole(direction) {
    return direction === "inbound" || direction === "user" ? "customer" : "assistant";
  }

  function renderConversationThread(conversation) {
    if (!conversation) {
      elements.conversationThread.innerHTML = `
        <div class="thread-state"><h3>Select a conversation</h3><p>Choose a customer from the list to view their messages.</p></div>`;
      return;
    }

    const customer = conversation.customer || {};
    const messages = conversation.messages || [];
    const avatar = channelAvatar(customer.platform);
    elements.conversationThread.innerHTML = `
      <header class="thread-header">
        <div class="customer-avatar ${escapeHtml(avatar.channel)}" aria-label="${escapeHtml(channelLabel(customer.platform))}">${escapeHtml(avatar.label)}</div>
        <div>
          <h3>${escapeHtml(customer.sender_id || `Customer #${customer.id}`)}</h3>
          <p>${escapeHtml(channelLabel(customer.platform))} · Conversation #${escapeHtml(conversation.id)}</p>
        </div>
        <span class="mode-badge ${conversation.mode === "human" ? "human" : "auto"}">${conversation.mode === "human" ? "Human support" : "AI active"}</span>
      </header>
      <div class="messages">
        ${messages.length ? messages.map((message) => {
          const role = messageRole(message.direction);
          return `<div class="message-row ${role}">
            <div class="message-bubble">
              <span class="message-author">${role === "customer" ? "Customer" : "AI agent"}</span>
              <p>${escapeHtml(message.body)}</p>
              <time datetime="${escapeHtml(message.created_at || "")}">${escapeHtml(formatDate(message.created_at))}</time>
            </div>
          </div>`;
        }).join("") : `<div class="thread-state"><p>No messages in this conversation.</p></div>`}
      </div>`;
  }

  function selectConversation(id) {
    state.selectedConversationId = Number(id);
    [...elements.conversationList.querySelectorAll(".conversation-item")].forEach((item) => {
      item.classList.toggle("active", Number(item.dataset.conversationId) === state.selectedConversationId);
    });
    renderConversationThread(state.conversations.find((conversation) => conversation.id === state.selectedConversationId));
  }

  function renderConversationList() {
    if (!state.conversations.length) {
      elements.conversationList.replaceChildren();
      elements.conversationThread.innerHTML = "";
      elements.conversationThread.appendChild(elements.conversationEmpty);
      elements.conversationEmpty.hidden = false;
      return;
    }

    elements.conversationList.innerHTML = state.conversations.map((conversation) => {
      const customer = conversation.customer || {};
      const messages = conversation.messages || [];
      const lastMessage = messages[messages.length - 1];
      const avatar = channelAvatar(customer.platform);
      return `<button class="conversation-item" type="button" data-conversation-id="${escapeHtml(conversation.id)}">
        <span class="customer-avatar small ${escapeHtml(avatar.channel)}" aria-label="${escapeHtml(channelLabel(customer.platform))}">${escapeHtml(avatar.label)}</span>
        <span class="conversation-summary">
          <span class="conversation-name">${escapeHtml(customer.sender_id || `Customer #${customer.id}`)}</span>
          <span class="conversation-preview">${escapeHtml(lastMessage?.body || "No messages")}</span>
        </span>
        <span class="conversation-side">
          <span class="mini-channel">${escapeHtml(channelLabel(customer.platform))}</span>
          <span>${messages.length} msg${messages.length === 1 ? "" : "s"}</span>
        </span>
      </button>`;
    }).join("");
    selectConversation(state.selectedConversationId || state.conversations[0].id);
  }

  async function loadConversations() {
    elements.refreshConversations.disabled = true;
    elements.refreshConversations.textContent = "Refreshing…";
    try {
      const response = await fetch(`${API_BASE}/admin/conversations`, { headers: { Accept: "application/json" } });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || `The server returned ${response.status}.`);
      }
      state.conversations = await response.json();
      renderConversationList();
    } catch (error) {
      elements.conversationList.replaceChildren();
      elements.conversationThread.innerHTML = `<div class="thread-state error-state"><h3>Couldn’t load conversations</h3><p>${escapeHtml(error.message)}</p></div>`;
    } finally {
      elements.refreshConversations.disabled = false;
      elements.refreshConversations.textContent = "Refresh conversations";
    }
  }

  elements.filters.forEach((button) => {
    button.addEventListener("click", () => {
      state.filter = button.dataset.filter;
      elements.filters.forEach((item) => item.classList.toggle("active", item === button));
      renderTickets();
    });
  });

  elements.list.addEventListener("click", (event) => {
    const button = event.target.closest(".resolve-button");
    if (button) openResolveDialog(button.dataset.conversationId);
  });
  elements.confirmResolve.addEventListener("click", resolveConversation);
  elements.refresh.addEventListener("click", loadTickets);
  elements.retry.addEventListener("click", loadTickets);
  elements.conversationList.addEventListener("click", (event) => {
    const item = event.target.closest(".conversation-item");
    if (item) selectConversation(item.dataset.conversationId);
  });
  elements.refreshConversations.addEventListener("click", loadConversations);

  loadTickets();
  loadConversations();
})();
