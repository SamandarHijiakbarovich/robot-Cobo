"use strict";
const SABAB = {
  "01": "01 Ixtiyoriy tugatish", "02": "02 Reestrdan chiqarilgan", "03": "03 Sud qarori",
  "04": "04 Rahbari vafot etgan", "05": "05 Yer ijarasi bekor", "06": "06 Qamalgan / chet elda",
  "07": "07 Faoliyat boshlamagan",
};
const Q31 = {
  faol: "Faoliyat yuritmoqda", faol_emas: "Bino bor, faoliyat yo'q", boshqa_sub: "Boshqa subyekt",
  turarjoy: "Turar joy / bo'sh bino", kirish_yoq: "Kirish imkoni bo'lmadi",
};
const MANBA = {
  rahbar: "Rahbar / ta'sischi", hisobchi: "Hisobchi / xodim", mahalla_raisi: "Mahalla raisi",
  inspektor: "Profilaktika inspektori", hokim_yord: "Hokim yordamchisi", faol: "Xotin-qizlar faoli / yoshlar yetakchisi",
  bino_egasi: "Bino egasi", qoshni: "Qo'shni", oyla_ozasi: "Oila a'zosi", boshqa: "Boshqa",
};
const HOLAT = {
  ocr: "O'qilmoqda…", yangi: "Tekshiring", navbatda: "Navbatda", ishlanmoqda: "Topshirilmoqda…",
  topshirildi: "Topshirildi", xato: "Xato", nomalum: "Noma'lum — Kobo'da tekshiring",
};
const QULF = new Set(["navbatda", "ishlanmoqda", "topshirildi", "ocr", "nomalum"]);

let hudud = { tumanlar: [], mahallalar: {} };
const oxirgi = new Map();          // id -> JSON (o'zgarmagan qatorni qayta chizmaslik uchun)
const tbody = document.querySelector("#jadval tbody");
const $ = (s, el = document) => el.querySelector(s);

async function api(url, opts = {}) {
  if (opts.json !== undefined) {
    opts.body = JSON.stringify(opts.json);
    opts.headers = { "Content-Type": "application/json" };
  }
  const r = await fetch(url, opts);
  if (r.status === 401) { location.href = "/kirish"; throw new Error("kirish"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.xato || r.statusText);
  return d;
}

function opts(obj, tanlangan, bosh = "— tanlang —") {
  const o = [`<option value="">${bosh}</option>`];
  for (const [k, v] of Object.entries(obj)) o.push(`<option value="${k}"${k === tanlangan ? " selected" : ""}>${esc(v)}</option>`);
  return o.join("");
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const sana = (v) => (/^\d{2}\.\d{2}\.\d{4}$/.test(v) ? v.split(".").reverse().join("-") : v || "");

function qator(y) {
  const tum = Object.fromEntries(hudud.tumanlar.map((t) => [t.kod, t.nom]));
  const mah = hudud.mahallalar[y.tuman_kod] || {};
  const qulf = QULF.has(y.holat);
  const dis = qulf ? " disabled" : "";
  const tr = document.createElement("tr");
  tr.dataset.id = y.id;
  tr.className = qulf ? "qulf" : (y.xatolar.length ? "qizil" : "");
  const inp = (m, ph = "", type = "text") => `<input name="${m}" type="${type}" value="${esc(type === "date" ? sana(y[m]) : y[m])}" placeholder="${ph}"${dis}>`;
  const sel = (m, obj) => `<select name="${m}"${dis}>${opts(obj, y[m])}</select>`;
  tr.innerHTML = `
    <td><input type="checkbox" class="belgi"${qulf ? " disabled" : ""}></td>
    <td><img src="/rasm/${y.id}" loading="lazy" alt="ma'lumotnoma"><div class="kichik muted">${esc(y.fayl)}</div></td>
    <td>${inp("stir", "STIR (9 raqam)")}${inp("nomi", "Tashkilot nomi")}</td>
    <td>${sel("tuman_kod", tum)}${sel("mahalla_kod", mah)}</td>
    <td>${sel("sabab", SABAB)}${sel("q31", Q31)}</td>
    <td>${inp("hujjat_turi", "Hujjat turi")}${inp("hujjat_raqam", "Hujjat raqami")}${inp("hujjat_sana", "", "date")}</td>
    <td>${inp("faol_toxtagan", "", "date")}</td>
    <td>${sel("manba", MANBA)}${inp("manba_fio", "I.Familiya (lotin)")}${inp("manba_tel", "901234567")}</td>
    <td><span class="holat-${y.holat}">${HOLAT[y.holat] || y.holat}</span>
        ${y.natija ? `<div class="kichik">${esc(y.natija)}</div>` : ""}
        ${y.xatolar.length ? `<ul class="xatolar">${y.xatolar.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}</td>
    <td>${y.holat === "nomalum" ? `<button class="qayta" title="Kobo'da bu yozuv yo'qligini tekshirdim">Kobo'da yo'q — qayta ochish</button>`
          : qulf ? "" : `<button class="ochir" title="O'chirish">✕</button>`}</td>`;
  return tr;
}

async function yangila() {
  let d;
  try { d = await api("/api/yozuvlar"); } catch { return; }
  const h = d.holat;
  $("#holat").textContent = `Navbatda: ${h.navbatda_soni}` + (h.joriy_id ? ` · hozir #${h.joriy_id} topshirilmoqda` : "");
  $("#bosh").hidden = d.yozuvlar.length > 0;
  const bor = new Set();
  for (const y of d.yozuvlar) {
    bor.add(String(y.id));
    const j = JSON.stringify(y);
    let tr = tbody.querySelector(`tr[data-id="${y.id}"]`);
    if (tr && oxirgi.get(y.id) === j) continue;
    if (tr && tr.contains(document.activeElement)) continue;   // xodim yozayotgan qatorni buzmaymiz
    const belgi = tr && $(".belgi", tr).checked;
    const yangi = qator(y);
    if (belgi && !QULF.has(y.holat)) $(".belgi", yangi).checked = true;
    tr ? tr.replaceWith(yangi) : tbody.appendChild(yangi);
    oxirgi.set(y.id, j);
  }
  for (const tr of [...tbody.children]) if (!bor.has(tr.dataset.id)) tr.remove();
}

tbody.addEventListener("change", async (e) => {
  const el = e.target;
  const tr = el.closest("tr");
  if (!el.name || !tr) return;
  const d = { [el.name]: el.value };
  if (el.name === "tuman_kod") d.mahalla_kod = "";
  try { await api(`/api/yozuv/${tr.dataset.id}`, { method: "PATCH", json: d }); } catch (x) { alert(x.message); }
  oxirgi.delete(Number(tr.dataset.id));
  document.activeElement.blur();
  yangila();
});

tbody.addEventListener("click", async (e) => {
  if (e.target.tagName === "IMG") {
    $("#katta img").src = e.target.src;
    $("#katta").showModal();
  } else if (e.target.classList.contains("qayta")) {
    const id = e.target.closest("tr").dataset.id;
    if (!confirm("Kobo'da bu STIR bo'yicha yozuv YO'QLIGINI tekshirdingizmi? Aks holda ikki marta topshiriladi.")) return;
    await api(`/api/yozuv/${id}/qayta`, { method: "POST" });
    oxirgi.delete(Number(id));
    yangila();
  } else if (e.target.classList.contains("ochir")) {
    const id = e.target.closest("tr").dataset.id;
    if (!confirm("Bu ma'lumotnoma ro'yxatdan o'chirilsinmi?")) return;
    await api(`/api/yozuv/${id}`, { method: "DELETE" });
    yangila();
  }
});

const belgilangan = () => [...tbody.querySelectorAll(".belgi:checked")].map((c) => Number(c.closest("tr").dataset.id));
$("#hammasi").addEventListener("change", (e) => tbody.querySelectorAll(".belgi:not(:disabled)").forEach((c) => (c.checked = e.target.checked)));

async function navbatga(url, nom) {
  const ids = belgilangan();
  if (!ids.length) return alert("Avval qatorlarni belgilang (chap tomondagi katakcha).");
  if (url === "/api/topshir" && !confirm(`${ids.length} ta ma'lumotnoma ${nom}. Davom etilsinmi?`)) return;
  const r = await api(url, { method: "POST", json: { ids } });
  if (r.rad.length) alert(`${r.rad.length} tasi qabul qilinmadi — qizil qatorlardagi xatolarni tuzating.`);
  yangila();
}
$("#topshir").onclick = () => navbatga("/api/topshir", "Kobo'ga topshiriladi. Bu qaytarib bo'lmaydi");
$("#sinov").onclick = () => navbatga("/api/sinov", "sinab ko'riladi");

function hQiymatJoy() {
  const m = $("#h-maydon").value;
  const joy = $("#h-qiymat-joy");
  if (m === "q31") joy.innerHTML = `<select id="h-qiymat">${opts(Q31, "")}</select>`;
  else if (m === "sabab") joy.innerHTML = `<select id="h-qiymat">${opts(SABAB, "")}</select>`;
  else if (m === "manba_tel") joy.innerHTML = `<input id="h-qiymat" placeholder="901234567">`;
  else joy.innerHTML = `<input id="h-qiymat" type="date">`;
}
$("#h-maydon").onchange = hQiymatJoy;
$("#h-qolla").onclick = async () => {
  const ids = belgilangan();
  const qiymat = $("#h-qiymat").value;
  if (!ids.length || !qiymat) return alert("Qatorlarni belgilang va qiymatni kiriting.");
  await api("/api/hammasiga", { method: "POST", json: { maydon: $("#h-maydon").value, qiymat, ids } });
  oxirgi.clear();
  yangila();
};

async function yukla(files) {
  if (!files.length) return;
  const fd = new FormData();
  for (const f of files) fd.append("fayllar", f);
  $("#yuklash-holat").textContent = `${files.length} ta fayl yuklanmoqda…`;
  try {
    const r = await api("/api/yuklash", { method: "POST", body: fd });
    $("#yuklash-holat").textContent = `${r.ids.length} ta ma'lumotnoma qo'shildi, o'qilmoqda…` + (r.xatolar.length ? " " + r.xatolar.join("; ") : "");
  } catch (x) { $("#yuklash-holat").textContent = "Xato: " + x.message; }
  yangila();
}
const zona = $("#tashlash");
zona.addEventListener("dragover", (e) => { e.preventDefault(); zona.classList.add("ustida"); });
zona.addEventListener("dragleave", () => zona.classList.remove("ustida"));
zona.addEventListener("drop", (e) => { e.preventDefault(); zona.classList.remove("ustida"); yukla(e.dataTransfer.files); });
$("#fayl").addEventListener("change", (e) => yukla(e.target.files));

(async () => {
  hudud = await api("/api/hududlar");
  hQiymatJoy();
  await yangila();
  setInterval(yangila, 2000);
})();
