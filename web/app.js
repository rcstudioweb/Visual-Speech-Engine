"use strict";
const $ = (id) => document.getElementById(id);
const icons = {
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.4"/>',
  scan: '<path d="M3 8V5a2 2 0 012-2h3m8 0h3a2 2 0 012 2v3M3 16v3a2 2 0 002 2h3m8 0h3a2 2 0 002-2v-3M3 12h18"/>',
  lines: '<path d="M5 5h14M5 10h14M5 15h10M5 20h7"/>',
  silent: '<path d="M11 5 6 9H3v6h3l5 4zM16 9l6 6m0-6-6 6"/>',
  upload:
    '<path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 002 2h12a2 2 0 002-2v-4"/>',
  download:
    '<path d="M12 3v13m-5-5 5 5 5-5M4 16v3a2 2 0 002 2h12a2 2 0 002-2v-3"/>',
  sliders:
    '<path d="M4 6h6m4 0h6M4 12h10m4 0h2M4 18h2m4 0h10"/><circle cx="12" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
  captions:
    '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M6 12h4m4 0h4M6 16h12"/>',
  shield: '<path d="M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8 12l3 3 5-6"/>',
  trash: '<path d="M4 6h16m-14 0 1 15h10l1-15m-9 0V3h6v3m-5 4v7m4-7v7"/>',
  x: '<path d="m5 5 14 14M5 19 19 5"/>',
  play: '<path fill="currentColor" d="M6 4v16l13-8z"/>',
  pause: '<path stroke-width="4" d="M8 5v14m8-14v14"/>',
};
function icon(k) {
  return (
    '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    icons[k] +
    "</svg>"
  );
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
// Explanatory line illustration for the empty viewport. It contains no video or inference data.
function contours() {
  let svg =
    '<defs><linearGradient id="ember"><stop stop-color="#ad3828"/><stop offset=".32" stop-color="#ff7448"/><stop offset=".65" stop-color="#ff966b"/><stop offset="1" stop-color="#b93725"/></linearGradient></defs>';
  const curve = (s, u, v) => {
    let m = Math.max(0, 1 - u * u),
      center = 73 + 3 * Math.cos(3 * Math.PI * u) * m + 4 * u;
    let height =
      s < 0
        ? 46 * m * (1 - 0.28 * Math.exp(-70 * u * u) + 0.13 * Math.cos(8 * u))
        : 55 * Math.pow(m, 1.45);
    let gap = (s < 0 ? 6 : 10) * m * m;
    return [200 + 160 * u, center + s * (gap + (height - gap) * v)];
  };
  const line = (list, alpha, width) =>
    '<polyline points="' +
    list.map((a) => a.map((x) => x.toFixed(2)).join(",")).join(" ") +
    '" fill="none" stroke="url(#ember)" stroke-width="' +
    width +
    '" stroke-opacity="' +
    alpha +
    '"/>';
  for (let s of [-1, 1]) {
    for (let j = 0; j <= 15; j++)
      svg += line(
        Array.from({ length: 161 }, (_, i) => curve(s, i / 80 - 1, j / 15)),
        0.94 - j * 0.024,
        j % 15 ? 1 : 1.55,
      );
    for (let j = -34; j <= 34; j++)
      svg += line(
        Array.from({ length: 12 }, (_, i) =>
          curve(
            s,
            (j / 35) * (1 + 0.023 * Math.sin((Math.PI * i) / 11)),
            i / 11,
          ),
        ),
        0.36,
        0.7,
      );
  }
  $("lips").innerHTML = svg;
}
contours();
let hw,
  key = null,
  meta = null,
  faces = [],
  chosen = null,
  busy = false,
  results = [],
  last = -1,
  editing = false,
  selecting = false,
  scanID = 0;
const v = $("video"),
  stamp = (s, ms = false) => {
    let t = Math.round(s * 1000),
      pad = (n) => String(n).padStart(2, "0");
    return (
      (ms || t >= 3600000 ? pad(Math.floor(t / 3600000)) + ":" : "") +
      pad(Math.floor(t / 60000) % 60) +
      ":" +
      pad(Math.floor(t / 1000) % 60) +
      (ms ? "." + String(t % 1000).padStart(3, "0") : "")
    );
  };
function msg(s = "") {
  $("alert").textContent = s;
  $("alert").hidden = !s;
}
function node(type, cls = "", text = "") {
  const el = document.createElement(type);
  el.className = cls;
  el.textContent = text;
  return el;
}
function button(text, cls, on) {
  let b = node("button", cls, text);
  b.onclick = on;
  return b;
}
async function api(path, method = "GET", body) {
  const r = await fetch("/api/" + path, {
    method,
    headers: { "X-VSE": "local", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const out = await r.json();
  if (!r.ok)
    throw new Error(
      typeof out.detail === "string"
        ? out.detail
        : "Verifique a seleção e o intervalo.",
    );
  return out;
}
function prefs() {
  const pt = $("lang").value === "pt",
    p = $("profile").value,
    m = hw?.models;
  $("lmrow").hidden = !pt;
  $("lm").disabled = busy || !m?.lm;
  $("lmrow").title = m?.lm
    ? "Só reordena hipóteses que o modelo visual gerou."
    : "Instale o modelo de língua opcional.";
  const light =
    p === "fast" || !m?.full || (p === "auto" && hw?.available < 2.5);
  $("modelInfo").textContent = pt
    ? "CMU-MOSEAS PT · sem validação para PT-BR"
    : light
      ? "Auto-AVSR · INT8 em CPU" + (!m?.full ? " · versão leve" : "")
      : "Auto-AVSR · FP32 com atenção";
  $("run").disabled =
    busy || !meta || chosen === null || !m?.[$("lang").value] || editing;
  $("run").title =
    chosen === null ? "Selecione o rosto no início do trecho." : "";
  for (let id of ["from", "to", "whole", "choose", "markstart", "markend"])
    $(id).disabled = busy || !meta;
  for (let id of ["lang", "profile", "pick", "clear"]) $(id).disabled = busy;
  $("save").disabled = !results.length || busy || editing;
  $("marks").hidden = $("person").hidden = !meta;
  $("clear").hidden = !key;
  document
    .querySelectorAll(".tools button,.alt")
    .forEach((b) => (b.disabled = busy || editing));
}
async function initialize() {
  try {
    hw = await api("setup");
    $("health").textContent = "Motor local";
    $("machine").textContent =
      hw.ram +
      " GB de RAM · até " +
      hw.threads +
      " threads de inferência em CPU. CUDA é detectada ao carregar os modelos completos.";
    $("inventory").textContent =
      "Instalados neste computador — " +
      Object.entries({
        pt: "Português",
        en: "Inglês leve",
        full: "Inglês completo",
        lm: "Modelo de língua PT",
      })
        .filter(([k]) => hw.models[k])
        .map(([, s]) => s)
        .join(", ") +
      ".";
    if (!hw.models.pt && hw.models.en) $("lang").value = "en";
    if (!hw.models.pt || !hw.models.en)
      msg(
        "Há modelos ausentes. Consulte o instalador para habilitar os idiomas.",
      );
    prefs();
  } catch (e) {
    msg("Servidor desconectado. Inicie o motor local e recarregue a página.");
    $("health").textContent = "Desconectado";
  }
}
$("about").onclick = () => $("dialog").showModal();
$("close").onclick = () => $("dialog").close();
$("lang").onchange = $("profile").onchange = prefs;
$("pick").onclick = () => $("file").click();
$("file").onchange = () => {
  const f = $("file").files[0];
  $("file").value = "";
  if (f) upload(f);
};
window.addEventListener("dragover", (e) => {
  e.preventDefault();
  $("drop").classList.add("hover");
});
window.addEventListener("dragleave", () => $("drop").classList.remove("hover"));
window.addEventListener("drop", (e) => {
  e.preventDefault();
  $("drop").classList.remove("hover");
  if (e.dataTransfer.files.length && !busy && !key)
    upload(e.dataTransfer.files[0]);
});
function state(on) {
  busy = on;
  $("progress").hidden = !on;
  $("cancel").disabled = false;
  prefs();
}
function progress(label, fraction, elapsed, eta) {
  for (let bar of [$("bar"), $("prebar")]) {
    if (fraction == null) bar.removeAttribute("value");
    else bar.value = fraction;
  }
  $("step").textContent = $("waitlabel").textContent = label;
  $("timing").textContent =
    (fraction == null ? "" : Math.round(100 * fraction) + "%  ·  ") +
    (elapsed != null ? stamp(elapsed) + " decorridos" : "") +
    (eta ? "  ·  ~" + stamp(eta) + " restantes" : "");
}
let xhr;
function send(f) {
  return new Promise((resolve, reject) => {
    xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/import");
    xhr.setRequestHeader("X-VSE", "local");
    xhr.upload.onprogress = (e) =>
      progress(
        "Importando vídeo",
        e.lengthComputable ? e.loaded / e.total : null,
      );
    xhr.onload = () => {
      try {
        let r = JSON.parse(xhr.responseText);
        if (xhr.status !== 200) throw new Error(r.detail);
        resolve(r);
      } catch (e) {
        reject(e);
      }
    };
    xhr.onerror = () =>
      reject(new Error("Falha de conexão com o servidor local."));
    xhr.onabort = () => reject(new Error("Importação cancelada."));
    xhr.send(f);
  });
}
async function poll() {
  let parts = [];
  for (;;) {
    const j = await api("job/" + key + "?offset=" + parts.length);
    if (j.error) throw new Error(j.error);
    parts.push(...j.results);
    progress(j.stage, j.progress, j.elapsed, j.eta);
    if (j.state === "ready" && parts.length >= j.count) return { ...j, parts };
    if (parts.length >= j.count) await new Promise((r) => setTimeout(r, 400));
  }
}
$("cancel").onclick = async () => {
  if (!key) {
    xhr?.abort();
    return;
  }
  $("cancel").disabled = true;
  try {
    await api("job/" + key + "/cancel", "POST");
  } catch (e) {
    msg(e.message);
  }
};
async function upload(f) {
  if (key || busy) return;
  msg();
  state(true);
  $("drop").hidden = true;
  $("wait").hidden = false;
  progress("Importando vídeo", 0);
  try {
    key = (await send(f)).id;
    const j = await poll();
    meta = j.info;
    $("fileTitle").textContent = f.name;
    $("total").textContent = stamp(meta.duration);
    $("meta").textContent =
      meta.width +
      " × " +
      meta.height +
      "  ·  " +
      (meta.source_fps || 25) +
      " fps";
    $("seek").max = $("from").max = $("to").max = meta.duration;
    $("from").value = 0;
    $("to").value = meta.duration;
    $("film").hidden = $("controls").hidden = false;
    v.src = "/silent/" + key;
    setFaces(j.faces);
    if (meta.source_fps && meta.source_fps < 20)
      msg(
        "Poucos quadros por segundo no original. Repetir quadros não recupera movimentos perdidos.",
      );
  } catch (e) {
    msg(e.message);
    await erase(false);
  } finally {
    $("wait").hidden = true;
    state(false);
  }
}
async function erase(ask) {
  if (
    ask &&
    !confirm(
      "Apagar o vídeo local e todos os resultados desta sessão? Exporte antes de continuar.",
    )
  )
    return;
  ++scanID;
  v.pause();
  v.removeAttribute("src");
  v.load();
  if (key)
    try {
      await api("job/" + key, "DELETE");
    } catch (e) {
      if (ask) {
        msg(e.message);
        return;
      }
    }
  if (ask) msg();
  key = meta = chosen = null;
  faces = [];
  results = [];
  editing = selecting = false;
  last = -1;
  $("film").hidden = $("controls").hidden = true;
  $("drop").hidden = false;
  $("fileTitle").textContent = "MONITOR";
  $("private").innerHTML = icon("shield") + "Processado só neste computador";
  $("position").textContent = "00:00";
  $("seek").value = "0";
  $("from").value = "0";
  $("to").value = "";
  $("meta").textContent = "25 fps na análise";
  $("overlay").replaceChildren();
  render();
  prefs();
}
$("clear").onclick = () => erase(true);
function setFaces(ff) {
  faces = ff;
  chosen = ff.length === 1 ? 0 : null;
  selecting = true;
  $("who").textContent =
    chosen !== null
      ? "Rosto 1 selecionado"
      : ff.length
        ? "Escolha no vídeo"
        : "Nenhum rosto neste ponto";
  $("choose").textContent = "Buscar no início";
  prefs();
  overlay();
}
async function scan(t) {
  const id = ++scanID;
  msg();
  v.pause();
  v.currentTime = t;
  chosen = null;
  prefs();
  $("who").textContent = "Buscando rosto…";
  try {
    let ff = await api("job/" + key + "/faces?timepoint=" + t);
    if (id === scanID) setFaces(ff);
  } catch (e) {
    if (id === scanID) msg(e.message);
  }
}
function setStart() {
  let t = Math.max(0, Math.min(meta.duration - 0.4, Number($("from").value)));
  t = Math.round(t * 25) / 25;
  $("from").value = t;
  scan(t);
}
$("choose").onclick = $("from").onchange = setStart;
$("markstart").onclick = () => {
  $("from").value = v.currentTime;
  setStart();
};
$("markend").onclick = () => {
  $("to").value = Math.round(v.currentTime * 25) / 25;
};
$("whole").onclick = () => {
  $("from").value = "0";
  $("to").value = meta.duration;
  setStart();
};
function overlay() {
  const wrap = $("overlay");
  wrap.replaceChildren();
  if (!meta || !v.videoWidth) return;
  const scale = Math.min(
    v.clientWidth / v.videoWidth,
    v.clientHeight / v.videoHeight,
  );
  let w = v.videoWidth * scale,
    h = v.videoHeight * scale,
    x = (v.clientWidth - w) / 2,
    y = (v.clientHeight - h) / 2;
  if (
    selecting &&
    Math.abs(v.currentTime - Number($("from").value)) < 0.05 &&
    v.paused &&
    !busy
  ) {
    faces.forEach((f, i) => {
      let b = button("", i === chosen ? "selected" : "", () => {
        chosen = i;
        $("who").textContent = "Rosto " + (i + 1) + " selecionado";
        overlay();
        prefs();
      });
      b.setAttribute("aria-label", "Selecionar rosto " + (i + 1));
      b.append(node("span", "", String(i + 1)));
      const [l, t, a, d] = f.box;
      Object.assign(b.style, {
        left: x + l * w + "px",
        top: y + t * h + "px",
        width: a * w + "px",
        height: d * h + "px",
      });
      wrap.append(b);
    });
  } else {
    const seg = results[last];
    if (!seg?.track?.length) return;
    const frame = Math.round(((v.currentTime - seg.start) * 25) / 3);
    const points =
      seg.track[Math.max(0, Math.min(frame, seg.track.length - 1))];
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", v.clientWidth);
    svg.setAttribute("height", v.clientHeight);
    const poly = document.createElementNS(svg.namespaceURI, "polygon");
    poly.setAttribute(
      "points",
      [1, 3, 5, 7]
        .map((j) => x + points[j] * w + "," + (y + points[j + 1] * h))
        .join(" "),
    );
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", "#ff6540");
    poly.setAttribute("stroke-width", "2");
    svg.append(poly);
    wrap.append(svg);
  }
}
function ontime() {
  $("position").textContent = stamp(v.currentTime);
  $("seek").value = v.currentTime;
  let i = results.findIndex(
    (s) => v.currentTime >= s.start && v.currentTime < s.end,
  );
  if (last !== i) {
    $("rows").children[last]?.classList.remove("current");
    last = i;
    $("rows").children[i]?.classList.add("current");
  }
  overlay();
}
new ResizeObserver(overlay).observe(v);
v.onloadedmetadata = v.onseeked = v.ontimeupdate = ontime;
function animate() {
  if (!v.paused) {
    ontime();
    requestAnimationFrame(animate);
  }
}
v.onplay = () => {
  selecting = false;
  $("play").innerHTML = icon("pause");
  $("play").ariaLabel = "Pausar";
  animate();
};
v.onpause = () => {
  $("play").innerHTML = icon("play");
  $("play").ariaLabel = "Reproduzir";
};
$("play").onclick = () => (v.paused ? v.play() : v.pause());
$("seek").oninput = () => {
  selecting = false;
  v.currentTime = +$("seek").value;
};
$("speed").onchange = () => (v.playbackRate = +$("speed").value);
v.onclick = () => $("play").click();
v.onerror = () => {
  if (v.hasAttribute("src"))
    msg(
      "O navegador não conseguiu exibir H.264. Use uma versão atual do Chrome, Edge ou Safari.",
    );
};
async function processRange(index = -1) {
  if (busy || editing) return;
  const single = index >= 0,
    prior = results[index];
  const start = single ? prior.start : +$("from").value,
    end = single ? prior.end : +$("to").value;
  if (end - start < 0.39999 || end > meta.duration + 0.001) {
    msg("Confira o intervalo. Selecione pelo menos 0,4 s dentro do vídeo.");
    return;
  }
  if (
    !single &&
    results.some((s) => s.edited !== undefined) &&
    !confirm("Uma nova análise substitui as edições. Continuar?")
  )
    return;
  if (
    single &&
    prior.edited !== undefined &&
    !confirm("Substituir a edição deste trecho pela nova análise?")
  )
    return;
  let target = faces[chosen]?.box;
  if (single && (Math.abs(+$("from").value - start) > 0.01 || !target)) {
    state(true);
    progress("Localizando o rosto", null);
    let atStart;
    try {
      atStart = await api("job/" + key + "/faces?timepoint=" + start);
    } finally {
      state(false);
    }
    if (atStart.length === 1) target = atStart[0].box;
    else {
      $("from").value = start;
      $("to").value = end;
      v.pause();
      v.currentTime = start;
      setFaces(atStart);
      msg(
        "Selecione o rosto no início desse trecho e clique novamente em Reprocessar.",
      );
      return;
    }
  }
  if (!target) return;
  ++scanID;
  msg();
  v.pause();
  selecting = false;
  state(true);
  progress("Iniciando análise", 0);
  try {
    await api("job/" + key, "POST", {
      language: $("lang").value,
      profile: $("profile").value,
      lm: $("lang").value === "pt" && $("lm").checked,
      target,
      start,
      end,
    });
    const j = await poll();
    if (single) results.splice(index, 1, ...j.parts);
    else results = j.parts;
    $("private").textContent =
      "Análise concluída em " + j.elapsed.toFixed(1) + " s";
    v.currentTime = start;
    render();
    ontime();
  } catch (e) {
    msg(e.message);
  } finally {
    state(false);
  }
}
$("run").onclick = () => processRange();
function finalText(s) {
  return s.edited !== undefined ? s.edited : s.text;
}
function render() {
  const root = $("rows");
  root.replaceChildren();
  $("count").hidden = $("review").hidden = !results.length;
  $("empty").hidden = !!results.length;
  $("count").textContent = results.length;
  results.forEach((s, i) => {
    const row = node("article", last === i ? "current" : ""),
      head = node("div", "rowtop"),
      t = node("div", "tools");
    head.append(
      button(
        stamp(s.start, true).slice(s.start < 3600 ? 3 : 0) +
          " – " +
          stamp(s.end, true).slice(s.end < 3600 ? 3 : 0),
        "stamp",
        () => {
          selecting = false;
          v.pause();
          v.currentTime = s.start;
          ontime();
          $("stage").scrollIntoView({ block: "nearest", behavior: "smooth" });
        },
      ),
      node(
        "span",
        "tag " + s.status,
        s.edited !== undefined
          ? "Editado"
          : {
              unreadable: "Ilegível",
              hypothesis: "Hipótese",
              uncertain: "Incerto",
            }[s.status],
      ),
      t,
    );
    const content = node("div", "words");
    if (s.edited !== undefined || !s.text)
      content.textContent = finalText(s) || "[ilegível]";
    else
      s.text.split(" ").forEach((w, k) => {
        if (k) content.append(" ");
        content.append(s.ambiguous.includes(k) ? node("u", "", w) : w);
      });
    t.append(
      button("Editar", "link", () => {
        editing = true;
        prefs();
        const field = node("textarea");
        field.value = finalText(s);
        field.setAttribute("aria-label", "Editar hipótese");
        function finish() {
          editing = false;
          render();
          prefs();
        }
        const tools = node("div", "tools");
        tools.append(
          button("Salvar edição", "ghost", () => {
            s.edited = field.value.trim();
            finish();
          }),
          button("Cancelar", "link", finish),
        );
        if (s.edited !== undefined)
          tools.append(
            button("Restaurar original", "link", () => {
              delete s.edited;
              finish();
            }),
          );
        content.replaceChildren(field, tools);
        field.focus();
      }),
      button("Reprocessar", "ghost", () =>
        processRange(i).catch((e) => msg(e.message)),
      ),
    );
    row.append(head, content);
    if (s.warnings.length)
      row.append(node("p", "hint", s.warnings.join(" · ")));
    const details = node("details");
    details.append(
      node(
        "summary",
        "",
        s.alternatives.length
          ? "Ver recorte, evidências e alternativas"
          : "Ver detalhes da análise",
      ),
    );
    if (s.thumbnail) {
      const img = node("img");
      img.src = "data:image/png;base64," + s.thumbnail;
      img.alt = "Recorte central enviado ao modelo";
      details.append(img);
    }
    const m = s.metrics;
    if (m.width_px)
      details.append(
        node(
          "p",
          "",
          "Largura da boca ~" +
            m.width_px +
            " px · contraste " +
            m.contrast +
            " · variação de abertura " +
            m.aperture_range,
        ),
      );
    if (s.model)
      details.append(
        node(
          "p",
          "",
          s.model +
            " · " +
            s.device.toUpperCase() +
            " · " +
            (s.beam ? "beam " + s.beam : "CTC direto") +
            " · " +
            (s.lm ? "com reordenação" : "sem modelo de língua externo"),
        ),
      );
    if (s.ctc) details.append(node("p", "", "CTC — " + s.ctc));
    if (s.visual)
      details.append(node("p", "", "Hipótese visual — " + s.visual));
    if (s.lm) details.append(node("p", "", "Após reordenação — " + s.text));
    if (s.alternatives.length)
      details.append(node("p", "", "Alternativas disponíveis para edição"));
    for (const alt of s.alternatives)
      details.append(
        button(alt, "alt", () => {
          s.edited = alt;
          render();
          prefs();
        }),
      );
    row.append(details);
    root.append(row);
  });
  prefs();
}
function exportContent(format) {
  if (format === "JSON")
    return JSON.stringify(
      {
        version: 1,
        video: meta,
        notice: "Hipóteses visuais, sem probabilidade calibrada.",
        segments: results.map(({ thumbnail, track, ...s }) => ({
          ...s,
          final: finalText(s),
        })),
      },
      null,
      2,
    );
  const cues = results.map((s, i) => {
    const time = (t) =>
      stamp(t, true).replace(".", format === "SRT" ? "," : ".");
    const txt = (finalText(s) || "[ilegível]").replace(/\s+/g, " ").trim();
    if (format === "TXT")
      return (
        "[" +
        time(s.start) +
        " – " +
        time(s.end) +
        "] " +
        (s.edited !== undefined
          ? "[editado] "
          : s.status === "uncertain"
            ? "[incerto] "
            : "") +
        txt
      );
    const safe =
      (s.status === "uncertain" && s.edited === undefined ? "[incerto] " : "") +
      txt.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    return (
      (format === "SRT" ? i + 1 + "\n" : "") +
      time(s.start) +
      " --> " +
      time(s.end) +
      "\n" +
      safe
    );
  });
  return (
    (format === "VTT"
      ? "WEBVTT\n\n"
      : format === "TXT"
        ? "Leitura labial · hipóteses sujeitas a erro\n\n"
        : "") +
    cues.join(format === "TXT" ? "\n" : "\n\n") +
    "\n"
  );
}
$("save").onclick = () => ($("menu").hidden = !$("menu").hidden);
document.addEventListener("click", (e) => {
  if (!e.target.closest(".actions")) $("menu").hidden = true;
});
for (const b of $("menu").children)
  b.onclick = () => {
    let format = b.textContent;
    const a = node("a");
    a.href = URL.createObjectURL(
      new Blob([exportContent(format)], { type: "text/plain;charset=utf-8" }),
    );
    a.download = "leitura-labial." + format.toLowerCase();
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    $("menu").hidden = true;
  };
window.addEventListener("pagehide", (e) => {
  if (key && !e.persisted)
    fetch("/api/job/" + key, {
      method: "DELETE",
      headers: { "X-VSE": "local" },
      keepalive: true,
    }).catch(() => {});
});
initialize();
