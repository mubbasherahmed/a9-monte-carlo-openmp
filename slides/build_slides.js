// Builds slides/A9_presentation.pptx from the project's results CSVs.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.join(__dirname, "..");
const OUT = path.join(ROOT, "slides", "A9_presentation.pptx");

function csv(file) {
  const lines = fs.readFileSync(path.join(ROOT, "results", file), "utf8").split(/\r?\n/).filter(l => l && !l.startsWith("#"));
  const head = lines[0].split(",");
  return lines.slice(1).map(l => Object.fromEntries(l.split(",").map((v, i) => [head[i], isNaN(+v) || v === "" ? v : +v])));
}
const S = csv("summary.csv");
const CONC = csv("concurrent_summary.csv");
const ACC = csv("accuracy_summary.csv");
const pick = (f) => S.filter(r => Object.entries(f).every(([k, v]) => r[k] === v)).sort((a, b) => a.threads - b.threads);

const THEME = {
  name: "A9 Monte Carlo",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1A1A1A", lt1: "FFFFFF", dk2: "14342B", lt2: "EEF3EF",
    accent1: "257DE0", accent2: "F47230", accent3: "008A17", accent4: "F2A600",
    accent5: "6A4CE2", accent6: "EC4647", hlink: "257DE0", folHlink: "6A4CE2",
  },
};
const HEX = { blue: "257DE0", orange: "F47230", green: "008A17", red: "EC4647", violet: "6A4CE2", gray: "666666", grid: "E3E3E3", ink: "1A1A1A", pitch: "14342B", mint: "EEF3EF" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "A9 Monte Carlo Simulator";
const C = pres.SchemeColor;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.1, w: 11.7, h: 1.9, fontSize: 44, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.2, w: 11.7, h: 1.6, fontSize: 18, color: "CFE3D8", valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CLOSE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.6, w: 11.7, h: 1.2, fontSize: 40, bold: true, color: C.background1, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 2.1, w: 11.7, h: 4.6, fontSize: 20, color: C.background1, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.5, 0.6],
  slideNumber: { x: 12.3, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.gray, fontFace: "Calibri" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.95, fontSize: 32, bold: true, color: C.text2, valign: "middle" }, text: "" } },
  ],
});

// straight connector from (x1,y1) to (x2,y2)
function seg(slide, x1, y1, x2, y2, name) {
  slide.addShape(pres.shapes.LINE, { x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.max(Math.abs(y2 - y1), 0.001),
    flipV: y2 < y1, line: { color: "9AA9A2", width: 1.25 }, objectName: name });
}
function content(title, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
let section = "Intro";

function txt(s, text, o) { s.addText(text, { isTextBox: true, fontFace: "Calibri", color: HEX.ink, fontSize: 16, valign: "top", margin: 0, ...o }); }

function stat(s, x, y, w, big, label, color) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 1.55, fill: { color: C.background2 }, line: { type: "none" }, rectRadius: 0.12, objectName: "stat " + label });
  txt(s, big, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.75, fontSize: 36, bold: true, color: color || C.text2, fontFace: "Cambria" });
  txt(s, label, { x: x + 0.25, y: y + 0.95, w: w - 0.5, h: 0.5, fontSize: 13, color: HEX.gray });
}

const chartBase = () => ({
  catAxisLabelColor: HEX.gray, valAxisLabelColor: HEX.gray, catAxisLabelFontSize: 12, valAxisLabelFontSize: 12,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  valGridLine: { color: HEX.grid, size: 1 }, catGridLine: { style: "none" },
  catAxisLineColor: "BBBBBB", valAxisLineShow: false, legendFontSize: 12, legendColor: HEX.ink,
  showLegend: true, legendPos: "b", catAxisTitleFontSize: 12, valAxisTitleFontSize: 12,
  catAxisTitleColor: HEX.gray, valAxisTitleColor: HEX.gray, catAxisTitleFontFace: "+mn-lt", valAxisTitleFontFace: "+mn-lt",
});

// ---------- 1. title ----------
pres.addSection({ title: "Intro" });
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Intro" });
  s.addText("Who gets the random numbers?", { placeholder: "title" });
  s.addText([
    { text: "A9 · Parallel Monte Carlo: T20 chase and option pricing with OpenMP", options: { breakLine: true } },
    { text: "CSC-407 Parallel & Distributed Computing · Fall 2026 · Member 1 · Member 2 · Member 3", options: { fontSize: 14, color: "9DBFAE" } },
  ], { placeholder: "body" });
  s.addNotes("Member 1 (about 1 min). Introduce the team and the project: A9, a Starter project in Track A, OpenMP. Say the one-line message: speeding up Monte Carlo is easy, until threads share a random number generator.");
}

// ---------- 2. problem ----------
{
  const s = content("Two Monte Carlo models, millions of independent trials",
    "Member 1 (about 1.5 min). Monte Carlo = average of many random experiments; error falls as 1 over root N, so accuracy is expensive. T20 model: 166 to win off 120 balls, ball-by-ball probabilities change by phase and wickets lost. Option model: has an exact Black-Scholes answer, which we use as a correctness reference. Every trial is independent, so the work splits perfectly; the question is the random-number generator, which carries state.");
  txt(s, [
    { text: "T20 chase", options: { bold: true, fontSize: 20, color: C.text2, breakLine: true } },
    { text: "Need 166 off 120 balls. Every ball is random: dot, 1, 2, 3, 4, 6, wicket or wide. Odds change with the phase of the innings and wickets lost.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "European call option", options: { bold: true, fontSize: 20, color: C.text2, breakLine: true } },
    { text: "100 M simulated stock prices. Exact Black–Scholes value 8.0214 gives a built-in answer key.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "Every trial is independent, but every trial calls a random number generator, and a generator has state.", options: { italic: true, color: HEX.gray } },
  ], { x: 0.6, y: 1.6, w: 6.4, h: 5.0, fontSize: 16 });
  stat(s, 7.6, 1.6, 2.4, "36.2 %", "P(chasing side wins)", HEX.blue);
  stat(s, 10.3, 1.6, 2.4, "119", "deliveries per chase", HEX.blue);
  stat(s, 7.6, 3.45, 2.4, "8.0216", "MC price (± 0.0013)", HEX.green);
  stat(s, 10.3, 3.45, 2.4, "8.0214", "Black–Scholes exact", HEX.green);
  stat(s, 7.6, 5.3, 5.1, "2.9 s / 4.2 s", "best sequential time: 2 M chases / 100 M paths", C.text2);
}

// ---------- 3. design diagram ----------
section = "Design";
pres.addSection({ title: "Design" });
{
  const s = content("Design: give each thread its own random stream",
    "Member 2 (about 2 min). Walk the diagram left to right. Trials are split by an OpenMP for loop. Each thread has a private xoshiro256** generator; thread t jumps 2^128 steps t times, so streams never overlap. Each thread keeps private sums; only p merges are serial. Task graph: T1 about 2.9 s, T-infinity about one trial (1.5 microseconds) plus a log p reduction, so T1/T-inf is about a million: the algorithm is not the limit. Bottom row: the versions we compare. Per-block gives each block of 8192 trials its own seed, so the answer is bit-identical for any thread count.");
  const lanes = ["Thread 0", "Thread 1", "…", "Thread 11"];
  // source
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 2.2, w: 2.1, h: 2.6, fill: { color: C.background2 }, line: { color: C.text2, width: 1 }, rectRadius: 0.1, objectName: "trials" });
  txt(s, [{ text: "N trials", options: { bold: true, fontSize: 18, breakLine: true } }, { text: "2 M chases, split by omp for", options: { fontSize: 13, color: HEX.gray } }], { x: 0.75, y: 3.0, w: 1.8, h: 1.2, align: "center" });
  lanes.forEach((name, i) => {
    const y = 1.6 + i * 0.95;
    if (name !== "…") seg(s, 2.7, 3.5, 3.3, y + 0.35, "fan " + i);
    if (name === "…") { txt(s, "⋮", { x: 3.3, y, w: 6.3, h: 0.7, align: "center", fontSize: 22, color: HEX.gray }); return; }
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.3, y, w: 2.0, h: 0.7, fill: { color: HEX.blue }, line: { type: "none" }, rectRadius: 0.08, objectName: "rng " + i });
    txt(s, [{ text: name, options: { bold: true, breakLine: true } }, { text: "own xoshiro256**", options: { fontSize: 11 } }], { x: 3.35, y: y + 0.07, w: 1.9, h: 0.6, color: "FFFFFF", fontSize: 13, align: "center" });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.6, y, w: 2.0, h: 0.7, fill: { color: C.background2 }, line: { type: "none" }, rectRadius: 0.08, objectName: "loop " + i });
    txt(s, "chase loop", { x: 5.6, y: y + 0.2, w: 2.0, h: 0.35, align: "center", fontSize: 13 });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.9, y, w: 1.7, h: 0.7, fill: { color: C.background2 }, line: { type: "none" }, rectRadius: 0.08, objectName: "sum " + i });
    txt(s, "private sums", { x: 7.9, y: y + 0.2, w: 1.7, h: 0.35, align: "center", fontSize: 13 });
    seg(s, 9.6, y + 0.35, 10.1, 3.5, "join " + i);
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 10.1, y: 2.75, w: 2.6, h: 1.5, fill: { color: C.text2 }, line: { type: "none" }, rectRadius: 0.1, objectName: "merge" });
  txt(s, [{ text: "merge", options: { bold: true, fontSize: 18, breakLine: true } }, { text: "p critical sections → estimate ± SE", options: { fontSize: 12 } }], { x: 10.25, y: 3.0, w: 2.3, h: 1.1, color: "FFFFFF", align: "center" });
  // versions strip
  const v = [["perthread", "stream per thread", HEX.blue], ["perblock", "stream per 8192-trial block: bit-exact", HEX.orange], ["shared_crit", "one generator + omp critical", HEX.red], ["shared_atomic", "one atomic counter, lock-free", "C2570F"], ["shared_rand", "C library rand()", HEX.violet]];
  v.forEach(([name, desc, col], i) => {
    const x = 0.6 + i * 2.46;
    s.addShape(pres.shapes.OVAL, { x, y: 5.75, w: 0.28, h: 0.28, fill: { color: col }, line: { type: "none" }, objectName: "dot " + name });
    txt(s, [{ text: name, options: { bold: true, fontFace: "Consolas", fontSize: 13, breakLine: true } }, { text: desc, options: { fontSize: 12, color: HEX.gray } }], { x: x + 0.38, y: 5.7, w: 2.0, h: 0.95 });
  });
  txt(s, "T₁ / T∞ ≈ 2.9 s / 1.5 µs ≈ 10⁶: the task graph is not the limit", { x: 0.6, y: 5.15, w: 12.1, h: 0.4, fontSize: 14, italic: true, color: HEX.gray });
}

// ---------- 4. code ----------
{
  const s = content("Code: the whole parallel part is fifteen lines",
    "Member 2 (about 1.5 min). Point at: private generator built inside the parallel region; jump() for non-overlapping streams; schedule(runtime) so we can test schedules from the command line; nowait plus one critical merge per thread. The trial function is a template on the generator type, so every version runs the same trial code; only the generator changes. Mention two implementation details: the thread pool is started before timing, and we use steady_clock because MinGW's omp_get_wtime only has millisecond resolution.");
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 1.55, w: 7.6, h: 5.2, fill: { color: "1E2A25" }, line: { type: "none" }, rectRadius: 0.08, objectName: "code bg" });
  const code = [
    "#pragma omp parallel num_threads(p)",
    "{",
    "  Xoshiro256ss g(seed);            // private",
    "  for (int j = 0; j < tid; ++j)",
    "      g.jump();                    // +2^128 each",
    "  Acc local;                       // private sums",
    "  #pragma omp for schedule(runtime) nowait",
    "  for (long long i = 0; i < n; ++i) {",
    "      double x = t20_trial(g, params);",
    "      local.sum += x;  local.sumsq += x * x;",
    "  }",
    "  #pragma omp critical(merge)      // p merges",
    "  { total.sum += local.sum;",
    "    total.sumsq += local.sumsq; }",
    "}",
  ].join("\n");
  s.addText(code, { isTextBox: true, x: 0.85, y: 1.75, w: 7.2, h: 4.8, fontFace: "Consolas", fontSize: 16, color: "E8F1EC", valign: "top", margin: 0 });
  txt(s, [
    { text: "Same trial code everywhere", options: { bold: true, color: C.text2, fontSize: 18, breakLine: true } },
    { text: "t20_trial is a template on the generator type: only the random source changes between versions.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "Fair timing", options: { bold: true, color: C.text2, fontSize: 18, breakLine: true } },
    { text: "Baseline is a separate program compiled without OpenMP. Thread pool started before the timer. steady_clock, because MinGW's omp_get_wtime ticks in milliseconds.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "No races", options: { bold: true, color: C.text2, fontSize: 18, breakLine: true } },
    { text: "Only shared writes: p merges in a critical section, and a 64-byte-padded busy-time slot per thread." },
  ], { x: 8.6, y: 1.6, w: 4.2, h: 5.2, fontSize: 15 });
}

// ---------- 5. correctness ----------
section = "Results";
pres.addSection({ title: "Results" });
{
  const s = content("Correct: 59 of 59 checks pass, and rand() is caught",
    "Member 1 (about 1.5 min). Four kinds of check. Bit-exact: per-block version equals the sequential block-seeded run to all 12 digits for 6 thread counts and 3 schedules. Statistical: all versions within 3 standard errors of sequential. Analytic: option within 3 SE of Black-Scholes. Then the interesting one: run 30 seeds and compare the spread of answers with the reported standard error. rand() gives 0.29, which is 1 over root 12: on Windows each thread has its own hidden rand state starting at seed 1, so threads 1 to 11 replay the same chases. A simple comparison with sequential does not catch this at 2 threads.");
  stat(s, 0.6, 1.6, 3.0, "36 / 36", "bit-exact: per-block = sequential, any p, any schedule", HEX.orange);
  stat(s, 0.6, 3.35, 3.0, "16 / 16", "within 3 SE of the sequential answer", HEX.blue);
  stat(s, 0.6, 5.1, 3.0, "z = +0.20", "per-block price vs exact Black–Scholes", HEX.green);
  const rows = [
    [{ text: "version", options: { bold: true, color: "FFFFFF", fill: { color: C.text2 } } }, { text: "spread over 30 seeds ÷ reported SE", options: { bold: true, color: "FFFFFF", fill: { color: C.text2 } } }, { text: "verdict", options: { bold: true, color: "FFFFFF", fill: { color: C.text2 } } }],
    ["perthread", "0.91", "independent"],
    ["perblock", "1.08", "independent"],
    ["shared_atomic", "0.89", "independent"],
    ["shared_crit", "1.10", "independent"],
    [{ text: "shared_rand", options: { bold: true, color: HEX.red } }, { text: "0.29 ≈ 1/√12", options: { bold: true, color: HEX.red } }, { text: "11 threads replay one stream", options: { bold: true, color: HEX.red } }],
  ];
  s.addTable(rows, { x: 4.1, y: 1.6, w: 8.6, colW: [2.3, 3.4, 2.9], fontFace: "Calibri", fontSize: 15, color: HEX.ink, border: { type: "solid", pt: 0.75, color: "D5DDD9" }, rowH: 0.5, valign: "middle", objectName: "seed spread table" });
  txt(s, "A correct generator gives a ratio near 1. On Windows (UCRT) every thread has its own rand() state, and srand() only seeds the thread that calls it.", { x: 4.1, y: 5.0, w: 8.6, h: 1.0, fontSize: 15, color: HEX.gray, italic: true });
}

// ---------- 6. speedup ----------
{
  const s = content("7.9× on 12 threads with a private generator",
    "Member 3 (about 1.5 min). Speedup against the minimum of 5 runs of the separate sequential program; each point is the minimum of 5 timed runs after a warm-up. Near-linear up to 6 cores (4.8x), then slower growth: 7.9x for T20, 7.4x for the option at 12 threads. Per-block is within a few percent, so bit-exact reproducibility is free. Efficiency is already 0.88 at 2 threads; the next slides explain why.");
  const t = pick({ experiment: "scaling", model: "t20", version: "perthread" });
  const o = pick({ experiment: "scaling", model: "option", version: "perthread" });
  const labels = t.map(r => String(r.threads));
  const xs = t.map(r => r.threads);
  s.addChart(pres.charts.SCATTER, [
    { name: "threads", values: xs },
    { name: "T20 chase", values: t.map(r => +r.speedup.toFixed(2)) },
    { name: "Option price", values: o.map(r => +r.speedup.toFixed(2)) },
    { name: "Ideal", values: xs },
  ], { ...chartBase(), x: 0.6, y: 1.5, w: 8.0, h: 5.4, chartColors: [HEX.blue, HEX.green, "AAAAAA"], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 8,
    showCatAxisTitle: true, catAxisTitle: "threads p", showValAxisTitle: true, valAxisTitle: "speedup vs best sequential",
    valAxisMaxVal: 12, valAxisMinVal: 0, valAxisMajorUnit: 2, catAxisMinVal: 0, catAxisMaxVal: 12, catAxisMajorUnit: 2, objectName: "speedup chart" });
  stat(s, 9.0, 1.6, 3.7, "7.9×", "T20 at 12 threads (efficiency 0.66)", HEX.blue);
  stat(s, 9.0, 3.35, 3.7, "4.8×", "at 6 threads = 6 physical cores", C.text2);
  stat(s, 9.0, 5.1, 3.7, "0.88", "efficiency already at p = 2: why?", HEX.orange);
}

// ---------- 7. shared generators ----------
{
  const s = content("Shared generator: 12 threads run 4.6× slower",
    "Member 2 (about 2 min). Same work: 200 thousand chases, 24 million random numbers. With a critical section, every number needs the lock and the generator's cache line to move between cores: about 54 ns per number at 12 threads, against 1.7 ns with private generators. The atomic counter has no lock but every call still writes one shared cache line, so time stays flat at about 16 ns per number: lock-free is not contention-free. rand() looks fast here only because on Windows it is not actually shared, and it gives wrong statistics. Lesson: any shared state on the hot path caps speedup.");
  const versions = [["perthread", "Private generator", HEX.blue], ["shared_atomic", "Shared atomic counter", HEX.orange], ["shared_crit", "Shared + omp critical", HEX.red], ["shared_rand", "rand() (wrong answers)", HEX.violet]];
  const labels = pick({ experiment: "shared", model: "t20", version: "perthread" }).map(r => String(r.threads));
  s.addChart(pres.charts.LINE, versions.map(([v, name]) => ({ name, labels, values: pick({ experiment: "shared", model: "t20", version: v }).map(r => +r.t_min.toFixed(3)) })),
    { ...chartBase(), x: 0.6, y: 1.5, w: 8.0, h: 5.4, chartColors: versions.map(v => v[2]), lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 8,
      valAxisLogScaleBase: 10, valAxisMinVal: 0.01, valAxisMaxVal: 10, showCatAxisTitle: true, catAxisTitle: "threads p", showValAxisTitle: true, valAxisTitle: "seconds for 200 k chases (log)", objectName: "shared generator chart" });
  stat(s, 9.0, 1.6, 3.7, "54 ns", "per number, shared + critical, 12 threads", HEX.red);
  stat(s, 9.0, 3.35, 3.7, "16 ns", "atomic: lock-free, not contention-free", HEX.orange);
  stat(s, 9.0, 5.1, 3.7, "1.7 ns", "private generator, 12 threads (31× faster)", HEX.blue);
}

// ---------- 8. hardware limit ----------
section = "Analysis";
pres.addSection({ title: "Analysis" });
{
  const s = content("The gap to 12× is the hardware, not OpenMP",
    "Member 3 (about 2.5 min). Amdahl predicts about 12x: serial work is under 1e-5 of the run. Karp-Flatt says 3 to 14 percent 'serial', so something else grows with p. Experiment: run k copies of the sequential program at once, sharing nothing; that is the best any k-way split can reach. Runs were interleaved so all saw the same machine state. Two copies already each run 6 percent slower (the boost clock drops when more cores are busy); beyond 6, two threads share a core (SMT). OpenMP gets 97 to 101 percent of that ceiling up to 10 threads. At 12 it loses a few percent more: every hardware thread is busy, so any Windows background work delays one of our threads, and the loop waits for the slowest (imbalance rises to 1.2).");
  const t = CONC.filter(r => r.model === "t20").sort((a, b) => a.k - b.k);
  const xs = [1, ...t.map(r => r.k)];
  s.addChart(pres.charts.SCATTER, [
    { name: "k", values: xs },
    { name: "k independent processes", values: [1, ...t.map(r => +r.hw_speedup_max.toFixed(2))] },
    { name: "OpenMP, k threads", values: [1, ...t.map(r => +r.omp_speedup.toFixed(2))] },
    { name: "Ideal", values: xs },
  ], { ...chartBase(), x: 0.6, y: 1.5, w: 7.2, h: 5.4, chartColors: [HEX.green, HEX.blue, "AAAAAA"], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 8,
    valAxisMinVal: 0, valAxisMaxVal: 12, valAxisMajorUnit: 2, catAxisMinVal: 0, catAxisMaxVal: 12, catAxisMajorUnit: 2,
    showCatAxisTitle: true, catAxisTitle: "k (T20 model)", showValAxisTitle: true, valAxisTitle: "speedup / throughput", objectName: "hardware limit chart" });
  const reasons = [
    ["1", "Clock drops as cores wake", "2 lone copies each run 6–10 % slower; 6 copies 14–24 % slower. Laptop boost is shared."],
    ["2", "6 cores, 12 threads", "Above 6, two threads share one core (SMT): +49% for branchy T20, only +42% for the math-heavy option."],
    ["3", "At 12, the OS needs a core", "Background work delays one thread; OpenMP waits for the slowest (imbalance 1.02 → 1.2)."],
  ];
  reasons.forEach(([num, head, body], i) => {
    const y = 1.6 + i * 1.75;
    s.addShape(pres.shapes.OVAL, { x: 8.2, y, w: 0.55, h: 0.55, fill: { color: C.text2 }, line: { type: "none" }, objectName: "reason " + num });
    txt(s, num, { x: 8.2, y: y + 0.08, w: 0.55, h: 0.4, align: "center", color: "FFFFFF", bold: true, fontSize: 16 });
    txt(s, [{ text: head, options: { bold: true, fontSize: 17, color: C.text2, breakLine: true } }, { text: body, options: { fontSize: 14 } }], { x: 8.95, y: y - 0.02, w: 3.85, h: 1.6 });
  });
}

// ---------- 9. schedules + accuracy ----------
{
  const s = content("Static wins here, and more threads buy accuracy",
    "Member 1 (about 1.5 min). Schedules: per-chase work varies (28 to 135 deliveries), but each thread does 166 thousand chases, so the totals differ by only 0.015 percent. The load is already balanced; dynamic with chunk 1 just adds 2 million updates of a shared counter: 17 percent slower at 6 threads, 51 percent at 12. Accuracy: error falls with slope -0.49 and -0.51, theory -0.5. In a fixed time, 7.9 times more chases means the error shrinks by root 7.9, about 2.8 times: that is Gustafson's view of the same speedup.");
  const sch = ["static", "static:1", "dynamic:1", "dynamic:64", "dynamic:4096", "guided"];
  const get = (p) => sch.map(sc => +S.find(r => r.experiment === "schedule" && r.schedule === sc && r.threads === p).t_min.toFixed(2));
  s.addChart(pres.charts.BAR, [{ name: "6 threads", labels: sch, values: get(6) }, { name: "12 threads", labels: sch, values: get(12) }],
    { ...chartBase(), barDir: "col", barGrouping: "clustered", barGapWidthPct: 60, x: 0.6, y: 1.5, w: 6.1, h: 4.6, chartColors: [HEX.blue, HEX.orange],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.00",
      showTitle: true, title: "Time for 2 M chases (s)", titleFontSize: 14, titleColor: HEX.ink, valAxisMinVal: 0, valAxisMaxVal: 0.8, catAxisLabelFontSize: 11, objectName: "schedule chart" });
  const opt = ACC.filter(r => r.model === "option").sort((a, b) => a.trials - b.trials);
  const fmt = (n) => (n >= 1e6 ? n / 1e6 + "M" : n / 1e3 + "k");
  s.addChart(pres.charts.LINE, [
    { name: "RMS error (20 seeds)", labels: opt.map(r => fmt(r.trials)), values: opt.map(r => +r.rms_error.toPrecision(3)) },
    { name: "Reported standard error", labels: opt.map(r => fmt(r.trials)), values: opt.map(r => +r.mean_reported_se.toPrecision(3)) },
  ], { ...chartBase(), x: 6.9, y: 1.5, w: 5.9, h: 4.6, chartColors: [HEX.green, "AAAAAA"], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    valAxisLogScaleBase: 10, valAxisMinVal: 0.001, valAxisMaxVal: 1, showTitle: true, title: "Option price error vs trials (log)", titleFontSize: 14, titleColor: HEX.ink, catAxisLabelFontSize: 11, objectName: "accuracy chart" });
  txt(s, [
    { text: "dynamic:1 costs 17–51 %: ", options: { bold: true } },
    { text: "work per thread already differs by only 0.015 %.   " },
    { text: "Error slope −0.49 (theory −0.5): ", options: { bold: true } },
    { text: "12 threads in the same time → 2.8× smaller error." },
  ], { x: 0.6, y: 6.3, w: 12.1, h: 0.6, fontSize: 15 });
}

// ---------- 10. conclusion ----------
section = "Close";
pres.addSection({ title: "Close" });
{
  const s = pres.addSlide({ masterName: "CLOSE_DARK", sectionTitle: "Close" });
  s.addText("Takeaways", { placeholder: "title" });
  s.addText([
    { text: "Give every thread (or every block) its own random stream: 7.9× on 12 threads, 31× faster than sharing one.", options: { bullet: true, breakLine: true } },
    { text: "Lock-free is not contention-free; a broken generator can still pass a 'matches sequential' test.", options: { bullet: true, breakLine: true } },
    { text: "Measured gap to 12× = clock drop + SMT + OS noise; OpenMP itself gets 97–101 % of the hardware limit.", options: { bullet: true, breakLine: true } },
    { text: "Limits: one Windows laptop whose speed drifted ±8 % between sessions; teaching-grade T20 odds.", options: { bullet: true, color: "9DBFAE" } },
  ], { placeholder: "body", paraSpaceAfter: 14 });
  s.addNotes("Member 3 (about 1 min), then questions. Summarise the three findings and state the limitations honestly: single laptop, speed drift between sessions handled by per-experiment baselines and interleaving; T20 probabilities are typical averages rather than fitted data.");
}

(async () => {
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.SKILL + "/scripts/apply_theme.js");
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
