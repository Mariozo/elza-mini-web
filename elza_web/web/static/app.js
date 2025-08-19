const btnRec   = document.getElementById("btnRec");
const btnStop  = document.getElementById("btnStop");
const state    = document.getElementById("state");
const youBox   = document.getElementById("you");
const elzaBox  = document.getElementById("elza");
const player   = document.getElementById("player");

let mediaRecorder = null;
let chunks = [];
let sessionId = crypto.randomUUID();

function setState(s){ state.textContent = s; }
function enableRecUI(rec){
  btnRec.disabled  = rec;
  btnStop.disabled = !rec;
}

btnRec.addEventListener("click", async () => {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    chunks = [];
    mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
    mediaRecorder.ondataavailable = e => { if (e.data.size > 0) chunks.push(e.data); };
    mediaRecorder.onstop = onStop;
    mediaRecorder.start();
    setState("Klausās… runā latviski");
    enableRecUI(true);
  } catch (e) {
    console.error(e);
    setState("Mikrofona kļūda: " + e.message);
  }
});

btnStop.addEventListener("click", () => {
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
    enableRecUI(false);
  }
});

async function onStop() {
  setState("Apstrādā audio…");
  const blob = new Blob(chunks, { type: "audio/webm" });
  chunks = [];

  // 1) STT
  const fd = new FormData();
  fd.append("file", blob, "voice.webm");
  let sttText = "";
  try {
    const sttRes = await fetch("/stt", { method: "POST", body: fd });
    if (!sttRes.ok) throw new Error(await sttRes.text());
    const sttJson = await sttRes.json();
    sttText = (sttJson.text || "").trim();
    youBox.value = sttText;
  } catch (e) { setState("STT kļūda"); console.error(e); return; }

  // 2) GPT
  setState("Domā…");
  let reply = "";
  try {
    const chatRes = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: sttText, session_id: sessionId })
    });
    if (!chatRes.ok) throw new Error(await chatRes.text());
    const chatJson = await chatRes.json();
    reply = (chatJson.text || "").trim();
    elzaBox.value = reply;
  } catch (e) { setState("CHAT kļūda"); console.error(e); return; }

  // 3) TTS
  setState("Runā…");
  try {
    const ttsRes = await fetch("/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: reply })
    });
    if (!ttsRes.ok) throw new Error(await ttsRes.text());
    const ttsBlob = await ttsRes.blob(); // audio/mpeg
    player.src = URL.createObjectURL(ttsBlob);
    await player.play();
    setState("Gatavs");
  } catch (e) { setState("TTS kļūda"); console.error(e); }
}
