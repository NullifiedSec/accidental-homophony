const $ = id => document.getElementById(id);
const modes = ["literal", "canonical", "relaxed"];
const pretty = key => key.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
const pct = v => v == null ? "—" : v === 0 ? "0%" : v < .000001 ? "<0.0001%" : (v * 100).toFixed(v < .001 ? 5 : 2) + "%";
const precisePct = v => v == null ? "—" : v === 0 ? "0%" : Number((v * 100).toPrecision(7)) + "%";
const ratio = v => v == null ? "Undefined" : v.toFixed(2) + "×";
const pp = v => v == null ? "—" : (v * 100).toFixed(3) + " pp";
const num = v => v.toLocaleString("en-US");
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function select(label, options, initial, onChange) {
  const wrap = el("label", label);
  const input = el("select");
  for (const [value, name] of options) {
    const option = el("option", name);
    option.value = value;
    input.append(option);
  }
  input.value = initial;
  input.addEventListener("change", onChange);
  wrap.append(input);
  return [wrap, input];
}
async function load(name) {
  const response = await fetch("results/" + name + ".json");
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
function dataTable(headers, rows) {
  const wrap = el("div", null, "table-scroll");
  wrap.tabIndex = 0;
  wrap.setAttribute("aria-label", "Experiment results");
  const table = el("table");
  const head = table.createTHead().insertRow();
  for (const h of headers) {
    const th = el("th", h); th.scope = "col"; head.append(th);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    row.forEach((value, i) => {
      const cell = el(i === 0 ? "th" : "td", value);
      if (i === 0) cell.scope = "row";
      tr.append(cell);
    });
  }
  wrap.append(table);
  return wrap;
}
function stat(label, value) {
  const item = el("div", null, "stat");
  item.append(el("strong", value), el("span", label));
  return item;
}
function sourceLink(name) {
  const link = el("a", "Aggregate report ↗", "source");
  link.href = "results/" + name + ".json";
  return link;
}
function metricRow(label, result) {
  return [label, pct(result.languages.bn.standardized_rate), pct(result.languages.en.standardized_rate), ratio(result.rate_ratio)];
}
const rateHeaders = ["Condition", "Bangla", "English", "Ratio"];
const opts = values => values.map(v => [v, pretty(v)]);
const cardSpecs = [
  {
    number:"001", title:"Baseline match rates", files:["pilot"],
    description:"Any listed pronunciation; unadjusted rates.",
    caveat:"Equal covered-word samples have different raw frequency-rank ranges.",
    render:([r], controls, output) => {
      const [label, input] = select("Sample", opts(["equal_covered","fixed_raw_rank"]), "equal_covered", draw);
      controls.append(label);
      function draw() {
        output.replaceChildren(dataTable(["Normalization","Bangla","English"], modes.map(m => {
          const d = r.modes[m][input.value];
          return [pretty(m), pct(d.bn.rate) + " (" + d.bn.hits + "/" + d.bn.n + ")", pct(d.en.rate) + " (" + d.en.hits + "/" + d.en.n + ")"];
        })));
      }
      draw();
    }
  },
  {
    number:"002", title:"Controlled comparison", files:["matched"],
    description:"Overlap-standardized rates over shared strata.",
    caveat:"Rank, IPA token and vowel counts are proxies, not equivalent lexical or syllable populations.",
    render:([r], controls, output) => {
      const [label,input] = select("Control design", opts(Object.keys(r.modes.canonical)), "rank_length", draw);
      controls.append(label);
      function draw() { output.replaceChildren(dataTable(rateHeaders, modes.map(m => metricRow(pretty(m),r.modes[m][input.value])))); }
      draw();
    }
  },
  {
    number:"003", title:"Dictionary filtering", files:["filtered-audit"],
    description:"Sensitivity to upstream phone-inventory filtering.",
    caveat:"Inventory filtering does not identify native words or remove all borrowing. Sparse denominators can inflate ratios.",
    render:([r], controls, output) => {
      const [label,input] = select("Normalization", opts(modes), "canonical", draw);
      controls.append(label);
      function draw() { output.replaceChildren(dataTable(rateHeaders, Object.entries(r.scenarios).map(([k,v]) => metricRow(pretty(k),v.modes[input.value])))); }
      draw();
    }
  },
  {
    number:"004", title:"Lexical metadata audit", files:["lexical-audit"],
    description:"Canonical candidates filtered by spelling-level lexical flags.",
    caveat:"Flags are not sense-level etymologies; denominators stay fixed. The historical live metadata cache is not publicly redistributed.",
    render:([r], controls, output) => output.replaceChildren(dataTable(["Policy","Bangla hits","English hits","Ratio"], Object.entries(r.policies).map(([k,v]) => [pretty(k),v.languages.bn.hits,v.languages.en.hits,ratio(v.rate_ratio)])))
  },
  {
    number:"005", title:"Phonetic feature distance", files:["feature-distance","feature-distance-rank-50000"],
    description:"Cumulative nearest-target match rates at five feature-edit thresholds.",
    caveat:"Zero distance is feature equivalence, not acoustic identity. Unsupported breathy stops reduce Bangla coverage.",
    render:(reports, controls, output) => {
      const [rangeLabel,range] = select("Raw frequency ranks", [["0","Top 2,000"],["1","Top 50,000"]], "1", draw);
      const [policyLabel,policy] = select("Coverage",opts(["complete","any"]),"complete",draw);
      controls.append(rangeLabel,policyLabel);
      function draw() {
        const r = reports[Number(range.value)];
        output.replaceChildren(dataTable(rateHeaders,r.threshold_units.map(t => metricRow(String(t/r.distance_divisor),r.analyses[policy.value][String(t)]))));
      }
      draw();
    }
  },
  {
    number:"006", title:"Randomized baselines", files:["randomized-rank-2000","randomized-rank-50000"],
    description:"Observed Bangla–English gap against conditional permutation nulls.",
    caveat:"The stricter null does not make the observed gap unusual. Exploratory p-values are model-conditional, not causal attribution.",
    render:(reports,controls,output) => {
      const [label,input] = select("Raw frequency ranks", [["0","Top 2,000"],["1","Top 50,000"]], "1", draw);
      controls.append(label);
      function draw() {
        const r = reports[Number(input.value)];
        output.replaceChildren(dataTable(["Model","Observed gap","Null mean","Upper-tail p"],Object.entries(r.models).map(([k,v]) => {
          const s = v.summaries.gap;
          return [pretty(k),pp(s.observed),pp(s.null_mean),s.upper_tail_p.toFixed(3)];
        })),el("p",num(r.trials) + " trials per model · one deterministic source variant", "muted"));
      }
      draw();
    }
  }
];
async function renderExperiment(spec) {
  const card = el("article",null,"experiment");
  card.append(el("p","Experiment " + spec.number,"eyebrow"),el("h3",spec.title),el("p",spec.description,"muted"));
  const controls = el("div",null,"controls");
  const output = el("div","Loading…");
  card.append(controls,output,el("p",spec.caveat,"notice"));
  for (const file of spec.files) card.append(sourceLink(file));
  $("experiments").append(card);
  try {
    const reports = await Promise.all(spec.files.map(load));
    spec.render(reports,controls,output);
  } catch (err) {
    output.replaceChildren(el("p","Report unavailable: " + err.message,"notice"));
  }
}
const designNotes = {
  dictionary:"Shared IPA token and vowel-character strata; one deterministic pronunciation per spelling. Japanese and Hindi are included without frequency control. Explicit Vietnamese tone letters cause zero overlap in this design.",
  frequency:"Adds frequency-rank bands. Japanese and Hindi are excluded because the pinned frequency files are unavailable. The shared support and budget differ from the dictionary design.",
  dictionary_segmental:"Post-hoc sensitivity: IPA tone letters removed and length strata recomputed. This discards lexical distinctions; changes cannot be attributed solely to tone removal.",
  frequency_segmental:"Frequency-controlled post-hoc tone-letter removal. Japanese and Hindi are excluded. Recomputed strata and budgets change the comparison population."
};
async function matrixExplorer() {
  try {
    const report = await load("multilingual-matrix");
    let selection = ["bn","ja"];
    function current() { return report.designs[$("design").value]; }
    function showPair(source,target) {
      selection = [source,target];
      const d = current(), matrix = d.modes[$("mode").value];
      for (const b of $("matrix").querySelectorAll("button")) {
        b.setAttribute("aria-pressed",String(b.dataset.source === source && b.dataset.target === target));
      }
      const pair = $("pair");
      const stats = el("div",null,"pair-stats");
      stats.append(stat("Expected match rate",precisePct(matrix[source][target])),stat("Reverse direction",precisePct(matrix[target][source])),stat("Target draw budget",num(d.target_sample_size)));
      pair.replaceChildren(el("h3",report.source_labels[source] + " → " + report.source_labels[target]),stats,el("p",num(d.coverage[source].supported_words) + " of " + num(d.coverage[source].eligible_words) + " source spellings in shared strata; " + num(d.coverage[target].supported_words) + " target spellings eligible for sampling.","muted"));
    }
    function draw() {
      const d = current(), matrix = d.modes[$("mode").value], langs = d.languages;
      const max = Math.max(...langs.flatMap(s => langs.map(t => matrix[s][t] ?? 0)));
      const table = el("table",null,"matrix-table");
      const caption = el("caption","Expected match rates by source and target");
      caption.className = "muted";
      table.append(caption);
      const head = table.createTHead().insertRow();
      head.append(el("th","Source ↓ / target →"));
      for (const lang of langs) {
        const th = el("th",lang.toUpperCase()); th.scope = "col"; th.title = report.source_labels[lang]; head.append(th);
      }
      const body = table.createTBody();
      for (const s of langs) {
        const row = body.insertRow();
        const th = el("th",report.source_labels[s]); th.scope = "row"; row.append(th);
        for (const t of langs) {
          const td = row.insertCell();
          const value = matrix[s][t];
          if (value == null) { td.textContent = "—"; td.className = "diagonal"; continue; }
          const fraction = max ? value/max : 0;
          const level = $("scale").value === "sqrt" ? Math.sqrt(fraction) : fraction;
          const rgb = [237,244,238].map((c,i) => Math.round(c + ([23,109,99][i]-c)*level));
          const button = el("button",pct(value));
          button.type = "button";
          button.style.setProperty("--cell-bg","rgb(" + rgb.join(",") + ")");
          // Choose black or white using the actual sRGB luminance of the cell.
          const linear = c => c/255 <= .04045 ? c/255/12.92 : ((c/255+.055)/1.055)**2.4;
          const luminance = rgb.map(linear).reduce((sum,c,i) => sum + c*[.2126,.7152,.0722][i],0);
          button.style.setProperty("--cell-fg",luminance > .179 ? "#000" : "#fff");
          button.dataset.source = s; button.dataset.target = t;
          button.setAttribute("aria-label",report.source_labels[s] + " to " + report.source_labels[t] + ": " + precisePct(value));
          button.addEventListener("click",() => showPair(s,t));
          td.append(button);
        }
      }
      $("matrix").replaceChildren(table);
      $("matrix-status").textContent = langs.length + " languages · " + d.shared_strata + " shared strata · " + num(d.target_sample_size) + " target draws per language";
      $("legend-max").textContent = pct(max);
      $("design-note").textContent = designNotes[$("design").value];
      if (!selection.every(x => langs.includes(x))) selection = [langs[0],langs[1]];
      showPair(...selection);
    }
    for (const id of ["design","mode","scale"]) $(id).addEventListener("change",draw);
    draw();
  } catch (err) {
    $("matrix-status").textContent = "Matrix unavailable: " + err.message;
    $("design-note").textContent = "Serve the repository root over HTTP, or inspect the raw JSON report.";
  }
}
$("experiments").replaceChildren();
await Promise.all([matrixExplorer(), ...cardSpecs.map(renderExperiment)]);
$("experiments").setAttribute("aria-busy","false");
