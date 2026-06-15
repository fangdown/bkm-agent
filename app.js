let conversationId = null;

const form = document.querySelector("#chatForm");
const input = document.querySelector("#messageInput");
const submitButton = form.querySelector("button");
const messages = document.querySelector("#messages");
const teamGrid = document.querySelector("#teamGrid");
const typeAnalysis = document.querySelector("#typeAnalysis");
const scrollLatest = document.createElement("button");
let stickToBottom = true;

const statLabels = {
  hp: "HP",
  attack: "攻击",
  defense: "防御",
  "special-attack": "特攻",
  "special-defense": "特防",
  speed: "速度"
};

const toolLabels = {
  search_pokemon: "查询宝可梦数据",
  get_type_matchups: "分析属性克制",
  get_move_detail: "查询招式详情"
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function addMessage(role, text) {
  const item = document.createElement("div");
  item.className = `message ${role}`;
  item.textContent = text;
  messages.appendChild(item);
  scrollToLatest("auto");
  return item;
}

function getTraceTitle(traces, pending = false) {
  if (!pending) return "工具调用详情";
  if (!traces?.length) return "调用工具中";

  const titles = [...new Set(traces.map(trace => toolLabels[trace.tool] || trace.tool))];
  return titles.length > 3
    ? `调用 ${traces.length} 个工具：${titles.slice(0, 3).join(" → ")}...`
    : `调用工具：${titles.join(" → ")}`;
}

function addToolTrace(traces, pending = false, beforeNode = null) {
  if (!traces?.length && !pending) return null;

  const item = document.createElement("section");
  item.className = "tool-trace";
  item.innerHTML = `
    <button class="tool-trace-toggle" type="button" aria-expanded="false">
      <span></span>
      <i>›</i>
    </button>
    <div class="tool-trace-body" hidden></div>
  `;

  const button = item.querySelector(".tool-trace-toggle");
  const body = item.querySelector(".tool-trace-body");
  updateToolTrace(item, traces, pending);
  button.addEventListener("click", () => {
    const expanded = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!expanded));
    body.hidden = expanded;
  });

  messages.insertBefore(item, beforeNode);
  scrollToLatest("auto");
  return item;
}

function updateToolTrace(item, traces, pending = false) {
  if (!item) return;

  const title = item.querySelector(".tool-trace-toggle span");
  const body = item.querySelector(".tool-trace-body");
  title.textContent = getTraceTitle(traces, pending);
  body.innerHTML = traces?.length ? traces.map((trace, index) => `
    <div class="tool-step">
      <span>${index + 1}</span>
      <div>
        <strong>${escapeHtml(toolLabels[trace.tool] || trace.tool)}</strong>
        <p>${escapeHtml(formatToolArguments(trace.arguments))}</p>
        <small>${escapeHtml(trace.summary || "已完成")}</small>
      </div>
    </div>
  `).join("") : `
    <div class="tool-step pending-step">
      <span>·</span>
      <div>
        <strong>正在判断需要调用的工具</strong>
        <small>等待模型选择并执行工具</small>
      </div>
    </div>
  `;
}

function formatToolArguments(argumentsValue = {}) {
  const parts = Object.entries(argumentsValue).map(([key, value]) => `${key}: ${value}`);
  return parts.join("，") || "无参数";
}

function readSseEvents(buffer, onEvent) {
  const parts = buffer.split("\n\n");
  const rest = parts.pop() || "";

  for (const part of parts) {
    const lines = part.split("\n");
    const event = lines.find(line => line.startsWith("event: "))?.slice(7);
    const dataLine = lines.find(line => line.startsWith("data: "));
    if (!event || !dataLine) continue;

    onEvent(event, JSON.parse(dataLine.slice(6)));
  }

  return rest;
}

function updateScrollButton() {
  const distanceToBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight;
  stickToBottom = distanceToBottom < 96;
  scrollLatest.hidden = stickToBottom;
}

function scrollToLatest(behavior = "smooth") {
  messages.scrollTo({top: messages.scrollHeight, behavior});
  stickToBottom = true;
  scrollLatest.hidden = true;
}

function updateSubmitState() {
  submitButton.disabled = input.disabled || !input.value.trim();
}

function renderStats(stats) {
  return Object.entries(stats).map(([name, value]) => `
    <div class="stat">
      <span>${escapeHtml(statLabels[name] || name)}</span>
      <div><i style="width:${Math.min(value, 160) / 160 * 100}%"></i></div>
      <b>${escapeHtml(value)}</b>
    </div>
  `).join("");
}

function renderTeam(cards, team) {
  if (!cards.length) {
    teamGrid.className = "team-grid empty";
    teamGrid.textContent = "暂无队伍";
    return;
  }

  teamGrid.className = "team-grid";
  teamGrid.innerHTML = cards.map(card => {
    const meta = team.find(item => item.name === card.name) || {};
    return `
      <article class="pokemon-card">
        <img src="${escapeHtml(card.artwork || card.sprite)}" alt="${escapeHtml(card.name)}">
        <div class="pokemon-main">
          <h3>${escapeHtml(card.name)}</h3>
          <div class="types">${card.types.map(type => `<span>${escapeHtml(type)}</span>`).join("")}</div>
          <p>${escapeHtml(meta.role || "")}</p>
          <small>${escapeHtml(meta.reason || "")}</small>
        </div>
        <div class="stats">${renderStats(card.stats)}</div>
      </article>
    `;
  }).join("");
}

function renderAnalysis(items) {
  typeAnalysis.innerHTML = (items || []).map(item => `<li>${escapeHtml(item)}</li>`).join("");
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;

  input.value = "";
  input.disabled = true;
  updateSubmitState();
  addMessage("user", message);
  let traceBlock = null;
  const pending = addMessage("assistant pending", "思考中");

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({conversation_id: conversationId, message})
    });
    if (!response.ok || !response.body) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.error || "请求失败");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    const traces = [];
    let buffer = "";
    let streamError = "";
    let finished = false;
    let assistantMessage = null;

    function finishRequest() {
      finished = true;
      pending.remove();
      input.disabled = false;
      updateSubmitState();
      input.focus();
      if (stickToBottom) scrollToLatest();
    }

    while (true) {
      const {done, value} = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, {stream: true});
      buffer = readSseEvents(buffer, (event, data) => {
        if (event === "trace") {
          traces.push(data);
          if (!traceBlock) traceBlock = addToolTrace([], true, pending);
          updateToolTrace(traceBlock, traces, true);
        }

        if (event === "result") {
          conversationId = data.conversation_id;
          if (traceBlock) updateToolTrace(traceBlock, traces, false);
          pending.remove();
          assistantMessage = addMessage("assistant", data.result.message || "");
          renderTeam(data.cards || [], data.result.team || []);
          renderAnalysis(data.result.type_analysis || []);
        }

        if (event === "delta") {
          if (!assistantMessage) {
            pending.remove();
            assistantMessage = addMessage("assistant", "");
          }
          assistantMessage.textContent += data.delta || "";
          if (stickToBottom) scrollToLatest("auto");
        }

        if (event === "done") {
          finishRequest();
        }

        if (event === "error") {
          streamError = data.error || "请求失败";
        }
      });

      if (streamError) throw new Error(streamError);
      if (finished) {
        reader.cancel();
        break;
      }
    }

    if (!finished) finishRequest();
  } catch (error) {
    pending.remove();
    addMessage("assistant error", String(error));
    input.value = message;
  } finally {
    if (!finished) {
      input.disabled = false;
      updateSubmitState();
      input.focus();
    }
  }
});

input.addEventListener("input", updateSubmitState);

scrollLatest.className = "scroll-latest";
scrollLatest.type = "button";
scrollLatest.textContent = "↓";
scrollLatest.setAttribute("aria-label", "回到最新消息");
scrollLatest.hidden = true;
scrollLatest.addEventListener("click", () => scrollToLatest());
messages.after(scrollLatest);
messages.addEventListener("scroll", updateScrollButton);

addMessage("assistant", "告诉我你的对战需求，例如：推荐一支能应对喷火龙、水箭龟和妙蛙花的平衡队。");
updateSubmitState();
