/* ==========================================================
   Logic trang chat (static/index.html)
   - Gửi câu hỏi tới /api/chat, nhận câu trả lời từng mảnh và vẽ dần.
   - Cột trái: danh sách các cuộc trò chuyện để mở lại (nút ☰ để đóng/mở).
     + Khách: lưu trong trình duyệt (localStorage).
     + Đã đăng nhập: server lưu vào SQLite.
   ========================================================== */

const GUEST_KEY = "tamly_guest_convs_v1";  // khách: [{id, title, turns}], mới nhất ở đầu
const SIDE_KEY = "tamly_side_open";        // nhớ cột lịch sử đang đóng hay mở
const EXAMPLES = ["Em bị áp lực vì sắp thi cuối kỳ", "Làm sao để quản lý thời gian học tập?",
                  "Em hay mất ngủ vì lo lắng", "Em mâu thuẫn với bạn cùng nhóm, phải làm sao?"];
const NOTE_GUEST = "Chế độ khách: lịch sử chỉ lưu trong trình duyệt này. Đừng nhập tên, số điện thoại hay thông tin cá nhân.";
const NOTE_USER = "Lịch sử được lưu theo tài khoản của bạn. Đừng nhập tên, số điện thoại hay thông tin cá nhân.";

const $ = (id) => document.getElementById(id);
const chat = $("chat"), main = $("main"), input = $("input"), send = $("send"), convList = $("conv-list");

let turns = [];       // tin nhắn đang hiện: {role: "user" | "bot", text, kind?: "crisis" | "error"}
let user = null;      // tên người đang đăng nhập, null = khách
let convId = null;    // id cuộc trò chuyện đang mở, null = cuộc mới chưa gửi câu nào


// ---------- Gọi API ----------
async function api(url, options = {}) {  // trả về JSON, lỗi thì ném ra câu báo lỗi
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Thông tin không hợp lệ.");
  return data;
}

function postJSON(url, body) {
  return api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}


// ---------- Biến văn bản của Gemini thành HTML an toàn ----------
function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function inline(s) {  // **đậm** thành chữ đậm
  return s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
}

function format(text) {  // escape trước, rồi mới thêm thẻ (tránh chèn mã độc)
  let html = "", inList = false;
  for (const line of escapeHtml(text).split("\n")) {
    const m = line.match(/^\s*[-*+]\s+(.*)$/);
    if (m) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += "<li>" + inline(m[1]) + "</li>";
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      if (line.trim()) html += "<p>" + inline(line) + "</p>";
    }
  }
  return html + (inList ? "</ul>" : "");
}


// ---------- Vẽ khung chat ----------
function bubble(t) {  // một bong bóng tin nhắn
  const el = document.createElement("div");
  el.className = "msg " + t.role + (t.kind ? " " + t.kind : "");
  if (t.role === "user") el.textContent = t.text; else el.innerHTML = format(t.text);
  return el;
}

function render() {  // vẽ lại toàn bộ cuộc trò chuyện
  chat.innerHTML = "";
  if (!turns.length) {
    const w = document.createElement("div");
    w.className = "welcome";
    w.innerHTML = "<h2>Xin chào 👋</h2><div>Mình có thể trò chuyện về áp lực học tập, căng thẳng thi cử, thích nghi môi trường mới, mâu thuẫn bạn bè và quản lý thời gian.</div>";
    const chips = document.createElement("div");
    chips.className = "chips";
    for (const q of EXAMPLES) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.textContent = q;
      b.onclick = () => ask(q);
      chips.appendChild(b);
    }
    w.appendChild(chips);
    chat.appendChild(w);
  }
  for (const t of turns) chat.appendChild(bubble(t));
  main.scrollTop = main.scrollHeight;
}

function appendBubble(el) {  // thêm 1 bong bóng mới (có hiệu ứng hiện ra), không vẽ lại cả khung chat
  const welcome = chat.querySelector(".welcome");
  if (welcome) welcome.remove();
  el.classList.add("new");
  chat.appendChild(el);
  main.scrollTop = main.scrollHeight;
}

function nearBottom() {  // người dùng đang ở cuối khung chat (không cuộn lên đọc lại)
  return main.scrollHeight - main.scrollTop - main.clientHeight < 80;
}

// ---------- Lịch sử của khách (trong trình duyệt) ----------
function guestConvs() {
  try { return JSON.parse(localStorage.getItem(GUEST_KEY)) || []; } catch (e) { return []; }
}

function titleOf(list) {  // tên cuộc trò chuyện = câu hỏi đầu tiên
  const first = list.find((t) => t.role === "user");
  return first ? first.text.slice(0, 60) : "Cuộc trò chuyện";
}

function saveGuest() {  // khách: lưu cuộc đang mở vào trình duyệt; người đăng nhập đã được server lưu
  if (user || !turns.length) return;
  const list = guestConvs();
  let conv = list.find((c) => c.id === convId);
  const isNew = !conv;
  if (isNew) {  // câu đầu của cuộc mới: thêm vào đầu danh sách
    convId = Date.now();
    conv = { id: convId, title: titleOf(turns) };
    list.unshift(conv);
  }
  conv.turns = turns.slice(-60);
  try { localStorage.setItem(GUEST_KEY, JSON.stringify(list.slice(0, 30))); } catch (e) {}
  if (isNew) renderSidebar();  // vẽ SAU khi lưu để danh sách có cuộc mới
}


// ---------- Cột lịch sử bên trái ----------
let sidebarSeq = 0;  // đếm số lần vẽ, để bỏ kết quả của lần vẽ cũ về muộn (tránh hiện trùng)

async function renderSidebar() {
  const seq = ++sidebarSeq;
  const list = user ? await api("/api/conversations").catch(() => []) : guestConvs();
  if (seq !== sidebarSeq) return;
  convList.innerHTML = "";
  if (!list.length) convList.innerHTML = '<p class="side-empty">Chưa có cuộc trò chuyện nào.</p>';
  for (const c of list) {
    const item = document.createElement("div");
    item.className = "conv" + (c.id === convId ? " active" : "");
    const title = document.createElement("button");
    title.type = "button"; title.className = "conv-title"; title.textContent = c.title; title.title = c.title;
    title.onclick = () => openConversation(c.id);
    const del = document.createElement("button");
    del.type = "button"; del.className = "conv-del"; del.textContent = "×"; del.title = "Xóa cuộc trò chuyện";
    del.onclick = () => deleteConversation(c.id);
    item.append(title, del);
    convList.appendChild(item);
  }
}

async function openConversation(id) {
  if (send.disabled) return;  // đang chờ bot trả lời thì không đổi
  convId = id;
  turns = [];
  if (!user) {
    turns = (guestConvs().find((c) => c.id === id) || {}).turns || [];
    render(); renderSidebar(); closeSideOnMobile();
    return;
  }
  try {
    for (const m of await api(`/api/conversations/${id}/messages`)) {
      turns.push({ role: "user", text: m.question });
      turns.push(m.crisis ? { role: "bot", text: m.answer, kind: "crisis" } : { role: "bot", text: m.answer });
    }
  } catch (e) {
    turns = [{ role: "bot", text: e.message, kind: "error" }];
  }
  render(); renderSidebar(); closeSideOnMobile();
}

async function deleteConversation(id) {
  if (!confirm("Xóa cuộc trò chuyện này?")) return;
  if (user) {
    await api(`/api/conversations/${id}`, { method: "DELETE" }).catch((e) => alert(e.message));
  } else {
    try { localStorage.setItem(GUEST_KEY, JSON.stringify(guestConvs().filter((c) => c.id !== id))); } catch (e) {}
  }
  if (id === convId) newChat(); else renderSidebar();
}

function newChat() {  // cuộc cũ đã được lưu, chỉ cần mở khung trống
  if (send.disabled) return;
  convId = null; turns = [];
  render(); renderSidebar(); closeSideOnMobile(); input.focus();
}


// ---------- Đóng / mở cột lịch sử ----------
const isMobile = () => window.matchMedia("(max-width: 760px)").matches;

function setSide(open) {
  document.body.classList.toggle("side-closed", !open);
  if (!isMobile()) try { localStorage.setItem(SIDE_KEY, open ? "1" : "0"); } catch (e) {}
}

function closeSideOnMobile() {  // điện thoại: chọn xong thì đóng cột để thấy khung chat
  if (isMobile()) setSide(false);
}

// ---------- Giao diện sáng / tối (mặc định sáng, nhớ lựa chọn trong trình duyệt) ----------
const THEME_KEY = "tamly_theme";

function applyTheme(theme) {
  const dark = theme === "dark";
  if (dark) document.documentElement.dataset.theme = "dark"; else delete document.documentElement.dataset.theme;
  $("toggle-theme").textContent = dark ? "☀️" : "🌙";
  $("toggle-theme").title = dark ? "Giao diện sáng" : "Giao diện tối";
}

$("toggle-theme").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
  applyTheme(next);
};
applyTheme(document.documentElement.dataset.theme);

$("toggle-side").onclick = () =>setSide(document.body.classList.contains("side-closed"));
let savedSide = null;
try { savedSide = localStorage.getItem(SIDE_KEY); } catch (e) {}
setSide(!isMobile() && savedSide !== "0");  // máy tính: mở (trừ khi lần trước đóng); điện thoại: đóng


// ---------- Đăng nhập / đăng ký / đăng xuất ----------
async function setUser(name) {  // đổi giữa khách và người đăng nhập
  user = name; convId = null;
  $("hello").textContent = user ? "Xin chào, " + user : "";
  $("btn-login").hidden = $("btn-register").hidden = !!user;
  $("btn-logout").hidden = !user;
  $("foot-note").textContent = user ? NOTE_USER : NOTE_GUEST;
  turns = [];
  render(); renderSidebar();
}

function openDialog(id) {
  for (const d of document.querySelectorAll("dialog")) d.close();
  const d = $(id);
  d.querySelector("form").reset();
  d.querySelector(".form-error").textContent = "";
  d.showModal();
}

async function submitAccount(e, url, dialogId) {
  e.preventDefault();
  const form = e.target, error = form.querySelector(".form-error");
  const prefix = url.endsWith("register") ? "reg" : "login";
  const password = $(prefix + "-password").value;
  if (prefix === "reg" && password !== $("reg-password2").value) {
    error.textContent = "Mật khẩu nhập lại không khớp."; return;
  }
  try {
    const data = await postJSON(url, { username: $(prefix + "-username").value.trim(), password });
    $(dialogId).close();
    await setUser(data.username);
  } catch (err) {
    error.textContent = err.message;
  }
}

// Đăng nhập bằng Google: nút Google trả về ID token, gửi lên /api/google để server kiểm tra rồi đặt cookie như thường
async function initGoogle() {
  const { google_client_id: clientId } = await api("/api/config").catch(() => ({}));
  if (!clientId) return;  // chưa cấu hình GOOGLE_CLIENT_ID trong .env: giữ ẩn nút Google
  const script = document.createElement("script");
  script.src = "https://accounts.google.com/gsi/client";
  script.onload = () => {
    google.accounts.id.initialize({ client_id: clientId, callback: googleSignedIn });
    const width = Math.min(320, window.innerWidth - 72);
    for (const el of document.querySelectorAll(".google-btn"))
      google.accounts.id.renderButton(el, { theme: "outline", size: "large", text: "signin_with", locale: "vi", width });
    for (const el of document.querySelectorAll(".google-area")) el.hidden = false;
  };
  document.head.appendChild(script);
}

async function googleSignedIn(resp) {
  const dialog = document.querySelector("dialog[open]");
  try {
    const data = await postJSON("/api/google", { credential: resp.credential });
    if (dialog) dialog.close();
    await setUser(data.username);
  } catch (err) {
    if (dialog) dialog.querySelector(".form-error").textContent = err.message;
  }
}

$("btn-login").onclick = () => openDialog("login-dialog");
$("btn-register").onclick = () => openDialog("register-dialog");
$("to-register").onclick = (e) => { e.preventDefault(); openDialog("register-dialog"); };
$("to-login").onclick = (e) => { e.preventDefault(); openDialog("login-dialog"); };
for (const b of document.querySelectorAll("dialog .close")) b.onclick = () => b.closest("dialog").close();  // nút × và Hủy
for (const d of document.querySelectorAll("dialog"))  // bấm ra vùng tối bên ngoài hộp cũng đóng
  d.addEventListener("click", (e) => {
    const r = d.getBoundingClientRect();  // chỉ đóng khi điểm bấm nằm ngoài khung hộp (không tính phần lề bên trong)
    if (e.target === d && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) d.close();
  });
$("login-form").onsubmit = (e) => submitAccount(e, "/api/login", "login-dialog");
$("register-form").onsubmit = (e) => submitAccount(e, "/api/register", "register-dialog");
$("btn-logout").onclick = async () => {
  await api("/api/logout", { method: "POST" }).catch(() => {});
  await setUser(null);
};


// ---------- Gửi câu hỏi và nhận câu trả lời ----------
function historyForServer() {  // ghép các cặp (hỏi, đáp) thành công, lấy 3 lượt gần nhất
  const pairs = [];
  for (let i = 0; i + 1 < turns.length; i++)
    if (turns[i].role === "user" && turns[i + 1].role === "bot" && turns[i + 1].kind !== "error")
      pairs.push({ q: turns[i].text, a: turns[i + 1].text });
  return pairs.slice(-3);
}

async function ask(question) {
  question = question.trim();
  if (!question || send.disabled) return;
  const history = historyForServer();
  const userTurn = { role: "user", text: question };
  turns.push(userTurn); saveGuest(); appendBubble(bubble(userTurn));
  input.value = ""; input.style.height = "auto"; send.disabled = true;

  const typing = document.createElement("div");  // 3 chấm "đang gõ" cho tới khi có chữ đầu tiên
  typing.className = "msg bot typing";
  typing.innerHTML = "<span></span><span></span><span></span>";
  appendBubble(typing);

  let botTurn = null, botEl = null;  // lượt trả lời của bot, được vẽ dần khi chữ về
  try {
    const res = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, history, conversation_id: convId }),
    });
    if (!res.ok) {
      let detail = ""; try { detail = (await res.json()).detail; } catch (e) {}
      throw new Error(typeof detail === "string" && detail ? detail : "Câu hỏi không hợp lệ hoặc quá dài.");
    }

    // Server gửi từng dòng JSON: delta (một mảnh chữ), done (xong), error (lỗi)
    const reader = res.body.getReader(), decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let nl;
      while ((nl = buffer.indexOf("\n")) >= 0) {
        const raw = buffer.slice(0, nl).trim(); buffer = buffer.slice(nl + 1);
        if (!raw) continue;
        const ev = JSON.parse(raw);
        if (ev.type === "delta") {
          if (!botTurn) {
            typing.remove();
            botTurn = { role: "bot", text: "" }; turns.push(botTurn);
            botEl = bubble(botTurn); appendBubble(botEl);
          }
          const stick = nearBottom();  // đang cuộn lên đọc lại thì không kéo xuống
          botTurn.text += ev.text;
          botEl.innerHTML = format(botTurn.text);
          if (stick) main.scrollTop = main.scrollHeight;
        } else if (ev.type === "done") {
          if (botTurn && ev.crisis) botTurn.kind = "crisis";
          if (user && ev.conversation_id && ev.conversation_id !== convId) {  // câu đầu của cuộc mới: hiện vào cột lịch sử
            convId = ev.conversation_id;
            renderSidebar();
          }
        } else if (ev.type === "error") {
          throw new Error(ev.detail);
        }
      }
    }
    if (!botTurn) throw new Error("Không nhận được câu trả lời, bạn thử lại nhé.");
  } catch (e) {
    const msg = e.message === "Failed to fetch" ? "Không kết nối được máy chủ." : e.message;
    if (botTurn) botTurn.text += "\n\n(" + msg + ")";
    else {
      const errTurn = { role: "bot", text: msg, kind: "error" };
      turns.push(errTurn); typing.remove(); appendBubble(bubble(errTurn));
    }
  }
  typing.remove();
  if (botTurn) {  // chỉ cập nhật bong bóng vừa trả lời (màu nguy cấp, dòng báo lỗi), không vẽ lại cả khung → không nháy
    botEl.className = "msg bot" + (botTurn.kind ? " " + botTurn.kind : "");
    botEl.innerHTML = format(botTurn.text);
  }
  saveGuest(); send.disabled = false; input.focus();
}


// ---------- Ô nhập ----------
$("form").onsubmit = (e) => { e.preventDefault(); ask(input.value); };
$("new-chat").onclick = newChat;

input.addEventListener("keydown", (e) => {  // Enter gửi, Shift+Enter xuống dòng
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input.value); }
});

input.addEventListener("input", () => {  // ô nhập tự cao lên theo nội dung (tối đa 140px)
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
});

// Khi mở trang: hỏi server xem đã đăng nhập chưa
api("/api/me").then((d) => setUser(d.username)).catch(() => setUser(null));
initGoogle();
