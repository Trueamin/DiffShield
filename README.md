![DiffShield — Transformer & Busbar Differential Protection (ANSI 87T/87B/87Q/64REF/24) Workbench by Trueamin](docs/images/banner.png)

# DiffShield — Transformer & Busbar Differential Protection

[نسخه فارسی](#persian)

[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-10b981?style=flat-square&logo=python&logoColor=050a08)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib-f59e0b?style=flat-square&logoColor=050a08)](#architecture--repository-layout)
[![License: MIT](https://img.shields.io/badge/License-MIT-38bdf8?style=flat-square)](LICENSE)
[![By Trueamin](https://img.shields.io/badge/By-Trueamin-f43f5e?style=flat-square)](https://github.com/Trueamin)

**DiffShield** is an offline, zero-dependency **transformer and busbar differential protection workbench** built purely with the **Python 3.8+ standard library** (no NumPy, SciPy, or external simulation runtime required). It models a **125 MVA, 230/63 kV (`Dyn11`) power transformer** alongside a **4-bay 230 kV low-impedance busbar**, executing cycle-by-cycle differential trajectories across realistic internal faults, external through-fault CT saturation, magnetizing inrush, overexcitation, neutral-end earth faults, and commissioning vector-group mismatches.

### Core Modules

1. **IEC 60076 Vector-Group & Zero-Sequence Compensation (`diffshield/transformer.py`)** — 3×3 Clarke/delta phase-shift and zero-sequence trapping matrices for `Dyn11`, `Dyn1`, `Yd1`, `Ynyn0`, and `Dd0`, plus OLTC tap-mismatch evaluation (`±8` taps, `1.25%`/tap).
2. **Dual-Slope Percentage Differential Engine (`diffshield/relay87.py`)** — Implements `ANSI 87T` (`Is1`, `k1`, `k2`, knee point, `87H` unrestrained), **2nd-harmonic (`H2`) inrush restraint**, **5th-harmonic (`H5`) overexcitation blocking**, selectable **3-phase cross-blocking**, **negative-sequence differential (`ANSI 87Q`)**, **restricted earth fault (`ANSI 64REF`)**, and **Volts-per-Hertz (`ANSI 24`)**.
3. **Differential Relay DSP (`diffshield/dsp.py`)** — Full-Cycle DFT across harmonics `H1–H7`, `THD`, dead-angle zero-crossing dwell percentage, and Fortescue symmetrical components (`0/1/2`).
4. **Low-Impedance Busbar Differential (`diffshield/busbar.py`)** — 4-feeder 230 kV `ANSI 87B` with independent **check-zone supervision** and external saturated-CT stability verification.
5. **7 Transient 3-Phase Scenarios (`diffshield/scenarios.py`)** — 10-cycle (`200 ms`, `3200 Hz`, `50 Hz`) HV, LV, and neutral CT waveforms spanning normal load, internal faults, turn-to-turn faults, external CT saturation, inrush, overfluxing, earth faults, and commissioning errors.
6. **Standard Exports (`diffshield/exporters.py`)** — Standalone MATLAB verification script (`.m`), `IEEEtran` LaTeX summary table (`.tex`), dynamic trajectory CSV (`.csv`), Markdown report (`.md`), **SARIF 2.1.0**, and full JSON output.

> **Engineering Notice:** Always verify relay pickup, slope, harmonic-blocking, and vector-group settings using certified relay configuration software before commissioning energized transformers or busbars. See [`SECURITY.md`](SECURITY.md).

---

## Live Dual-Slope Trajectory Demo

*Animated cycle-by-cycle progression across four operating cases on the `125 MVA 230/63 kV (Dyn11)` dual-slope plane: (1) Internal 3-phase fault (`TRIP_87T`), (2) External through-fault with LV CT saturation stabilized below Slope-2 (`STABLE_RESTRAINED`), (3) Magnetizing inrush held by `H2 = 48.6%` (`BLOCKED_H2_INRUSH`), and (4) `1.24 pu V/f` overexcitation held by `H5 = 44.7%` while `ANSI 24` trips.*

![DiffShield animated dual-slope 87T trajectory across internal fault, CT saturation, inrush, and overfluxing](docs/images/diffshield-demo.gif)

---

## Visual Gallery (11 Assets)

Click any screenshot to inspect full resolution.

### 1. Internal 3-Phase Fault (`[01] DUAL-SLOPE 87T`)
![DiffShield dual-slope 87T characteristic showing internal 3-phase winding fault trajectory](docs/images/dual-slope-internal.png)
*HV (`4.8 pu`) and LV back-feed (`1.4 pu`) converge into the tank (`Ib = 3.10 pu`, `Id = 6.20 pu`, `H2 = 0.0%`), crossing into the crimson trip region.*

### 2. External Through-Fault with LV CT Saturation (`[01] DUAL-SLOPE 87T`)
![DiffShield dual-slope plane stabilizing heavy external through-fault under CT saturation](docs/images/dual-slope-ct-sat.png)
*At peak saturation (`Ib = 4.87 pu`, `Id = 1.87 pu`), a Slope-1-only setting (`1.46 pu` threshold) would falsely trip. Slope-2 (`2.75 pu` threshold) keeps the relay restrained.*

### 3. Magnetizing Inrush & 2nd-Harmonic Restraint (`[02] WAVEFORMS & HARM`)
![DiffShield HV magnetizing inrush waveform with dead-angle dwell and H2=48.6% spectrum](docs/images/inrush-waveforms.png)
*Energization with LV open produces unipolar peaks, zero-current dwell, and `H2 = 48.6%` (well above the `15%` blocking line), restraining `87T` cleanly.*

### 4. Core Overexcitation & 5th-Harmonic Blocking (`[02] WAVEFORMS & HARM`)
![DiffShield 1.24 pu V/f overexcitation waveform and H5=44.7% harmonic spectrum](docs/images/overflux-h5.png)
*Symmetrical overfluxing produces odd `H5 = 44.7%` with `0.0%` `H2`: `H5` blocking prevents a nuisance `87T` trip while `ANSI 24` trips on its `V/f` limit.*

### 5. IEC 60076 Vector-Group Matrix & Commissioning Check (`[03] VECTOR MATRIX`)
![DiffShield 3x3 Dyn11 compensation matrix and wrong Ynyn0 mismatch comparison](docs/images/vector-group-matrix.png)
*Illustrates the `3×3` `Dyn11` matrix `(Ia − Ic)/√3` shifting LV by `−30°` and trapping `I0`. Applying `Ynyn0` erroneously causes `Id = 0.469 pu` (false trip), whereas `Dyn11` lowers it to `0.085 pu`.*

### 6. Auxiliary Winding Protection: `87Q`, `64REF` & `ANSI 24` (`[04] 87Q · 64REF · 24`)
![DiffShield 87Q negative-sequence differential, 64REF earth fault, and ANSI 24 overexcitation cards](docs/images/aux-protection.png)
*Side-by-side summary of minor `5%` turn-to-turn fault detection (`87Q = 0.093 pu`), neutral-end earth fault (`64REF = 1.06 pu`), and `1.24 pu V/f` overexcitation (`ANSI 24 TRIP`).*

### 7. 4-Bay 230 kV Busbar Differential (`[05] BUSBAR 87B`)
![DiffShield 4-bay 230 kV busbar differential comparing external CT saturation and internal fault](docs/images/busbar-87b.png)
*Low-impedance `ANSI 87B` with independent check-zone supervision remains stable during a `38%`-saturated external feeder CT fault (`Id = 3.037 < 5.725 pu`) and trips cleanly on internal Zone-1 faults.*

### 8. 7-Scenario Verification Matrix & Ablations (`[06] 7-CASE MATRIX`)
![DiffShield complete 7-scenario protection matrix and harmonic/slope ablation checks](docs/images/scenario-matrix.png)
*Full outcome matrix across all `7` cases alongside restraint-disable ablation checks.*

### 9. System Architecture (`ARCHITECTURE`)
![DiffShield differential protection pipeline diagram](docs/images/architecture.png)
*Pure stdlib data flow from transient waveforms and vector-group compensation through DSP, dual-slope `87T`/`87B` logic, SQLite3 WAL logs, and 6 exports.*

---

## Formulations

### 1. `Dyn11` 3×3 Phase-Shift & Zero-Sequence Trap (`diffshield/transformer.py`)

For a `Dyn11` transformer where positive-sequence LV leads HV by `+30°`, applying:

$$I_{LV,\text{comp}} = \frac{1}{\sqrt{3}}\begin{bmatrix}1 & 0 & -1\\-1 & 1 & 0\\0 & -1 & 1\end{bmatrix}\begin{bmatrix}I_a\\I_b\\I_c\end{bmatrix}_{LV}$$

simultaneously subtracts any zero-sequence component (`I_a + I_b + I_c`) and shifts positive-sequence phasors by `−30°` into the HV reference frame (`I_HV + I_LV,comp ≈ 0` on balanced external load or through-faults).

### 2. Dual-Slope Percentage Differential (`diffshield/relay87.py`)

$$I_d = |\vec{I}_{HV,\text{comp}} + \vec{I}_{LV,\text{comp}}|, \qquad I_b = \frac{1}{2}\big(|\vec{I}_{HV,\text{comp}}| + |\vec{I}_{LV,\text{comp}}|\big)$$

$$I_{\text{thresh}}(I_b) = \min\!\left(I_{87H},\;\begin{cases}I_{s1}, & I_b \le I_{s1}/k_1\\k_1 I_b, & I_{s1}/k_1 < I_b \le I_{\text{knee}}\\\max(I_{s1}, k_1 I_{\text{knee}}) + k_2(I_b - I_{\text{knee}}), & I_b > I_{\text{knee}}\end{cases}\right)$$

Default settings: `Is1 = 0.25 pu`, `k1 = 30%`, `k2 = 75%`, `knee = 2.0 pu`, `87H = 8.0 pu`, `H2 >= 15%`, `H5 >= 35%`.

---

## Verified 7-Scenario Matrix

| Scenario | $I_b$ (pu) | $I_d$ (pu) | $H_2$ (%) | $H_5$ (%) | Active Elements | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `internal_3p_fault` | `3.10` | `6.20` | `0.0` | `0.0` | `87T` | **`TRIP_87T`** |
| `turn_to_turn_5pct` | `0.95` | `0.28` | `0.0` | `0.0` | `87Q` | **`TRIP_87Q`** |
| `external_through_ct_sat` | `4.87` | `1.87` | `30.6` | `5.3` | `RESTRAIN` | **`STABLE_RESTRAINED`** |
| `magnetizing_inrush` | `0.42` | `0.84` | `48.6` | `5.0` | `RESTRAIN` | **`BLOCKED_H2_INRUSH`** |
| `overexcitation_v_over_f` | `1.03` | `0.60` | `0.0` | `44.7` | `24:TRIP` | **`BLOCKED_H5_OVERFLUX`** |
| `earth_fault_64ref` | `0.84` | `0.21` | `0.0` | `0.0` | `87Q, 64REF` | **`TRIP_64REF`** |
| `ct_ratio_tap_mismatch` | `0.89` | `0.47` | `0.0` | `0.0` | `87T` | **`TRIP_87T`** |

---

## Quick Start & CLI Reference

Requires **Python 3.8+**. Zero external packages.

```bash
# Launch interactive 7-tab Transformer Bay Workbench (127.0.0.1:8108)
python3 diffshield.py --open

# Evaluate all 7 scenarios headlessly
python3 diffshield.py --demo --no-color

# Export all 6 engineering artifacts
python3 diffshield.py --demo --scenario external_through_ct_sat --no-color \
  --export-md diffshield-report.md \
  --export-matlab diffshield_verify.m \
  --export-latex diffshield_table.tex \
  --export-csv diffshield-trajectory.csv \
  --export-sarif diffshield.sarif.json \
  --export-json diffshield-analysis.json

# Run unit & integration test suite
python3 -m unittest discover -s tests -v
```

| Flag | Description | Default |
| --- | --- | --- |
| `--demo` | Evaluate all `7` scenarios and print matrix | off |
| `--scenario KEY` | Target scenario for detail exports | `external_through_ct_sat` |
| `--k1`, `--k2` | Dual-slope ratios | `0.30` / `0.75` |
| `--h2`, `--h5` | Harmonic blocking thresholds (%) | `15.0` / `35.0` |
| `--db FILE` | SQLite3 WAL run log path | `diffshield.db` |
| `--export-md/matlab/latex/csv/sarif/json` | Generate verification artifacts | — |
| `--host`, `--port` | Local web console bind host & port | `127.0.0.1:8108` |
| `--open` | Open browser automatically | off |
| `--no-color` | Disable ANSI escape codes | off |

---

## REST API

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Health status (`ok`, `service`, `version`) |
| `GET /api/bootstrap` | Scenario catalog, active analysis, 7-scenario matrix & SQLite WAL history |
| `GET /api/export?format=md\|matlab\|latex\|csv\|sarif\|json` | Download verification reports, scripts, or SARIF 2.1.0 |
| `POST /api/evaluate` | Re-run active scenario with custom `{k1_slope, k2_slope, h2_block_pct, h5_block_pct, cross_block, use_slope2, use_harmonic_restraint, setting_vector_group}` |
| `POST /api/busbar` | Evaluate 4-bay `87B` with `{scenario, slope_k, check_zone_en}` |

---

## Architecture & Repository Layout

```text
DiffShield/
├── diffshield.py               # CLI & localhost workbench entrypoint
├── diffshield/
│   ├── __init__.py             # Version metadata (1.0.0)
│   ├── dsp.py                  # Full-Cycle DFT, harmonics H1–H7, dwell angle & Fortescue
│   ├── transformer.py          # 125 MVA 230/63 kV parameters & 3x3 vector-group matrices
│   ├── relay87.py              # Dual-slope 87T, 87H, 87Q, 64REF, ANSI 24 & cross-blocking
│   ├── busbar.py               # 4-bay 230 kV low-impedance 87B + check-zone supervision
│   ├── scenarios.py            # 7 transient 3-phase 50 Hz scenarios (3200 Hz)
│   ├── engine.py               # Quarter-cycle locus runner, ablations & mismatch checks
│   ├── exporters.py            # MATLAB (.m), IEEEtran LaTeX (.tex), CSV, MD & SARIF 2.1.0
│   ├── store.py                # Thread-safe SQLite3 WAL run archive
│   ├── server.py               # Hardened HTTP server (CSP, 128 KB cap, traversal guard)
│   └── cli.py                  # Emerald/Amber ANSI matrix formatter
├── web/
│   ├── index.html              # 7-tab Transformer Bay Differential Console
│   ├── bay.css                 # Forest-obsidian, emerald & molten oil-amber styling
│   ├── plane87.js              # Dual-slope locus, waveforms, harmonics & 87B busbar canvases
│   ├── bay_app.js              # Interactive sliders, toggles & matrix loader
│   └── assets/favicon.svg      # Winding rings + bat emblem favicon
├── docs/images/                # Hero banner, animated demo GIF & 9 PNG figures
├── tests/test_diffshield.py    # Dyn11, dual-slope, 7-case, ablations, 87B, CLI & HTTP tests
├── .github/workflows/ci.yml    # GitHub Actions matrix (Python 3.9–3.12)
├── LICENSE                     # MIT License (c) 2026 Trueamin
├── SECURITY.md                 # Offline scope & commissioning notice
└── README.md                   # Bilingual EN/FA documentation
```

---

## Limitations & Roadmap

- **Current modeling scope:** Transformer core magnetization is synthesized analytically (unipolar inrush and odd-harmonic overexcitation waveforms) rather than via Jiles-Atherton hysteresis differential equations. Busbar `87B` evaluates steady-state/saturated fundamental phasors rather than transient sample-by-sample waveforms.
- **Roadmap:**
  - Dual-end `COMTRADE` ingestion bridging `FaultTrace` recordings directly into the `87T` dual-slope plane
  - 3-winding autotransformer (`YNyn0+d`) differential compensation
  - Sample-by-sample 2nd-harmonic **restraint vs. blocking** comparative modes (summed vs. per-phase)
  - Optional OLTC tap-position adaptive bias shifting (`87T-OLTC`)

## License & Author

Released under the [MIT License](LICENSE) — crafted by **Trueamin** ([github.com/Trueamin](https://github.com/Trueamin)).

---

<a id="persian"></a>
<div dir="rtl" align="right">

## معرفی فارسی

این پروژه یک جعبه‌ابزار آفلاین و بدون وابستگی خارجی برای تحلیل حفاظت دیفرانسیل ترانسفورماتور قدرت و شینه‌ی فشارقوی است که با کتابخانه‌ی استاندارد پایتون توسعه یافته و هفت سناریوی گذرای سه‌فاز را روی یک ترانسفورماتور ۱۲۵ مگاولت‌آمپر ۲۳۰ به ۶۳ کیلوولت با گروه برداری دلتا به ستاره زمین‌شده بررسی می‌کند.

### قابلیت‌های اصلی

- **جبران‌سازی گروه برداری و حذف مؤلفه‌ی صفر:**
  - پیاده‌سازی ماتریس‌های سه‌درسه‌ی جبران اختلاف فاز و حذف جریان توالی صفر برای گروه‌های برداری استاندارد دلتا و ستاره
  - امکان مقایسه بین تنظیم صحیح و تنظیم اشتباه در زمان راه‌اندازی به همراه اثر تغییر تپ‌چنجر
- **منطق حفاظت دیفرانسیل دوشیبه:**
  - تنظیم برخط جریان راه‌انداز، شیب اول، شیب دوم برای پایداری در برابر اشباع ترانس جریان، نقطه‌ی زانو و عنصر قطع آنی پرجریان
  - مهار هارمونیک دوم برای جلوگیری از عملکرد کاذب در هجوم مغناطیسی و مهار هارمونیک پنجم برای فوق‌تحریکی هسته به همراه قابلیت بلاک سه‌فاز متقاطع
- **عناصر تکمیلی حفاظت سیم‌پیچ و هسته:**
  - دیفرانسیل توالی منفی برای آشکارسازی اتصال حلقه‌های کم‌شدت سیم‌پیچ
  - حفاظت خطای زمین محدودشده برای پوشش انتهای نزدیک به نقطه‌ی خنثی در سیم‌پیچ ستاره‌ی زمین‌شده
  - پایش نسبت ولتاژ به فرکانس برای حفاظت هسته در برابر فوق‌تحریکی
- **حفاظت دیفرانسیل شینه‌ی ۲۳۰ کیلوولت:**
  - مدل‌سازی یک شینه‌ی چهارفیدری امپدانس‌پایین همراه با زون کنترل مستقل و بررسی پایداری در خطای خارجی همراه با اشباع ترانس جریان یکی از فیدرها
- **خروجی‌های استاندارد:**
  - تولید اسکریپت تأیید متلب، جدول لاتک، فایل مسیر حرکت سی‌اس‌وی، گزارش مارک‌داون، ساریف و جی‌سان

### خلاصه‌ی نتایج هفت سناریو

- **خطای سه‌فاز داخلی:** جریان دیفرانسیل ۶.۲۰ پریونیت و صدور فرمان قطع اصلی
- **اتصال پنج‌درصدی حلقه‌های سیم‌پیچ:** جریان دیفرانسیل فاز در زیر آستانه‌ی شیب اول، اما آشکارسازی توسط عنصر دیفرانسیل توالی منفی
- **خطای خارجی سنگین با اشباع ترانس جریان سمت فشارضعیف:** پایداری کامل زیر شیب دوم در برابر قطع کاذب در حالت تک‌شیبه
- **هجوم مغناطیسی هنگام برق‌دارسازی:** هارمونیک دوم ۴۸.۶ درصد و مهار کامل عملکرد کاذب
- **فوق‌تحریکی ۱.۲۴ پریونیت ولتاژ به فرکانس:** هارمونیک پنجم ۴۴.۷ درصد، مهار قطع دیفرانسیل و فعال شدن عنصر فوق‌تحریکی
- **خطای زمین نزدیک نقطه‌ی خنثی:** آشکارسازی دقیق توسط حفاظت خطای زمین محدودشده با جریان دیفرانسیل ۱.۰۶ پریونیت
- **عدم تطابق گروه برداری و تپ‌چنجر در حالت بار سالم:** افزایش جریان دیفرانسیل کاذب به ۰.۴۶۹ پریونیت در تنظیم اشتباه و کاهش به ۰.۰۸۵ پریونیت پس از اصلاح گروه برداری

### محدودیت‌ها

- شکل‌موج‌های هجوم مغناطیسی و فوق‌تحریکی به‌صورت تحلیلی مدل شده‌اند و از معادلات پسماند مغناطیسی هسته استفاده نمی‌کنند.
- بخش دیفرانسیل شینه بر پایه‌ی فازورهای حالت ماندگار و اشباع‌شده ارزیابی می‌شود.

### اجرا

</div>

```bash
python3 diffshield.py --open
python3 diffshield.py --demo --no-color
python3 -m unittest discover -s tests -v
```

<div dir="rtl" align="right">

### لایسنس و توسعه‌دهنده

منتشرشده تحت مجوز ام‌آی‌تی توسط **Trueamin**.

</div>
