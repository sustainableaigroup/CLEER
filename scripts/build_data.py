#!/usr/bin/env python3
"""
Build /data/v1/models.json and meta.json from the pipeline CSV export,
validating on the way. Fails loudly rather than publishing bad data.

    python3 scripts/build_data.py data/v1/cleer-dashboard-data.csv

Run in CI on every PR. A non-zero exit blocks the deploy.

Version strings and the "Data updated" date come from data/v1/release.json,
written by CLEER Manager with each release. The constants below are only
the fallback when that file is absent. With a release name in release.json,
a frozen copy of the three files is also written to data/v1/releases/<release>/.
"""
import sys, csv, json, math, hashlib, datetime, os, re

SCHEMA = "1.3.0"
# How the dashboard labels and explains each range. The 0926 ranges are the arithmetic mean ± 1 SD.
UNCERTAINTY = {
    "range_label": "1 SD",
    "description": ("Each figure is an estimate with a range of one standard deviation, shown as the "
                    "shaded band; open the model to see the range's ends. Open models are measured "
                    "directly, so they have a single tick marked \"measured\" and no range."),
}
ENGINE = "CLEER-Text-0926"
ACCOUNTING = "CAIEC-0926"
AA_SNAPSHOT = "2026-09"
DATA_UPDATED = "2026-09-29"   # date of the current data release
RELEASE = None                # e.g. "1226"; set from release.json
WATER = None                  # CAIWC version once water is published
VPREFIX = "vadj_"             # verbosity-adjusted copies of the result columns
BATCHES = [32, 64, 128, 256, 384]   # the fixed curve columns before 1.2.0 (curve_b32_wh ...)
OUT_DIR = os.path.join("data", "v1")

# Any published field matching these is an IP leak. The guard is the point.
FORBIDDEN = re.compile(
    r"(per[_ ]?token|\bwh_per_\w*token|\be_in\b|\be_out\b|\bintensity\b|"
    r"\bcache_price\w*|\btokens_in\w*|\btokens_out\w*|\buncached\b|"
    r"\bcached_tokens\b|\be_in_wh\w*|\be_out_wh\w*)", re.I)

BASES = {"CLEER proxy estimation", "CLEER TPU calibration", "Directly measured"}
errors, warnings = [], []


def err(m): errors.append(m)
def warn(m): warnings.append(m)
def num(v):
    if v in ("", None): return None
    try: return float(v)
    except ValueError: return None


def read_curve(r, nm, key):
    """An open model's batch curve: (batch sizes, energy per session at each).

    From schema 1.2.0 CLEER Manager writes each model's measured batch sizes in
    curve_batch_sizes and the energies in curve_wh (semicolon-separated, aligned).
    Older exports only have the five fixed columns curve_b32_wh ... curve_b384_wh.
    """
    sizes_text, wh_text = (r.get("curve_batch_sizes") or "").strip(), (r.get("curve_wh") or "").strip()
    if sizes_text or wh_text:
        sizes = [num(x) for x in sizes_text.split(";")]
        curve = [num(x) for x in wh_text.split(";")]
        if None in sizes or None in curve or len(sizes) != len(curve):
            err(f"{nm} [{key}]: curve_batch_sizes and curve_wh must be numbers of the same length")
            return None, None
        if any(b <= 0 or b != int(b) for b in sizes) or sizes != sorted(set(sizes)):
            err(f"{nm} [{key}]: batch sizes must be positive whole numbers in increasing order")
            return None, None
        if len(sizes) < 3:
            err(f"{nm} [{key}]: fewer than 3 batch curve points")
        if any(v <= 0 for v in curve):
            err(f"{nm} [{key}]: batch curve energy missing or non-positive")
        sel = num(r.get("selected_batch_size"))
        if sel is not None and sel not in sizes:
            err(f"{nm} [{key}]: selected batch size {sel:g} is not a point on the curve")
        return [int(b) for b in sizes], curve
    curve = [num(r.get(f"curve_b{b}_wh")) for b in BATCHES]
    if all(v is not None for v in curve):
        return list(BATCHES), curve
    err(f"{nm} [{key}]: open model missing batch curve points")
    return None, None


def load_release():
    """Read data/v1/release.json (written by CLEER Manager) if it exists."""
    global ENGINE, ACCOUNTING, AA_SNAPSHOT, DATA_UPDATED, RELEASE, WATER
    p = os.path.join(OUT_DIR, "release.json")
    if not os.path.exists(p):
        return
    with open(p, encoding="utf-8") as f:
        rel = json.load(f)
    ENGINE = rel.get("engine", ENGINE)
    ACCOUNTING = rel.get("accounting", ACCOUNTING)
    AA_SNAPSHOT = rel.get("aa_snapshot", AA_SNAPSHOT)
    DATA_UPDATED = rel.get("data_updated", DATA_UPDATED)
    RELEASE = rel.get("release") or None
    WATER = rel.get("water") or None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", DATA_UPDATED or ""):
        err(f"release.json: data_updated '{DATA_UPDATED}' is not YYYY-MM-DD")
    if RELEASE is not None and not re.fullmatch(r"\d{4}", RELEASE):
        err(f"release.json: release '{RELEASE}' should look like 1226 (month and year)")


def main():
    load_release()
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT_DIR, "cleer-dashboard-data.csv")
    if not os.path.exists(path):
        print(f"input not found: {path}"); sys.exit(1)

    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("no rows"); sys.exit(1)

    # --- IP guard on column names -------------------------------------------
    for col in rows[0].keys():
        if FORBIDDEN.search(col or ""):
            err(f"IP GUARD: column '{col}' looks like a per-token intensity and must not be published")

    models, workloads = {}, {}
    for r in rows:
        nm = (r.get("model_name") or "").strip()
        if not nm: continue
        key = f"{(r.get('use_case') or '').strip().lower()}.{(r.get('tier') or '').strip().lower()}"
        workloads.setdefault(key, {
            "use_case": r.get("use_case"), "tier": r.get("tier"),
            "unit": r.get("unit"), "description": r.get("dashboard_description")})

        m = models.setdefault(nm, {
            "name": nm, "kind": r.get("kind"), "provider": r.get("provider"),
            "serving": r.get("serving"), "estimation_basis": r.get("estimation_basis"),
            "confidence": num(r.get("confidence")), "hardware": r.get("hardware"),
            "intelligence_index": num(r.get("aa_intelligence_index")),
            "release_month": (r.get("release_month") or None),
            "selected_batch_size": num(r.get("selected_batch_size")),
            "batch_sizes": None,
            "proxies": [{"name": r.get(f"proxy_{i}"), "weight": num(r.get(f"proxy_{i}_w"))}
                        for i in range(1, 6) if (r.get(f"proxy_{i}") or "").strip()],
            "verbosity_factor": None,
            "development": None,
            "results": {},
            "results_verbosity_adjusted": {}})

        is_open = m["kind"] == "Open"

        # --- model development (CAIEC §9.5); the dashboard toggle adds it in the browser ---
        dr, du = num(r.get("dev_ratio")), num(r.get("dev_idle_uplift"))
        if dr is not None:
            if not 0 < dr < 10: err(f"{nm} [{key}]: dev_ratio {dr} outside plausible range")
            if du is not None and not 1 <= du < 2: err(f"{nm} [{key}]: dev_idle_uplift {du} outside plausible range")
            dev = {"ratio": dr, "idle_uplift": du if du is not None else 1.0}
            if m["development"] not in (None, dev): err(f"{nm}: development ratio differs between workloads")
            m["development"] = dev

        def quantity(p, q):
            """{mean, sd, lo, hi} for one quantity. lo/hi come from the CSV's *_lo/*_hi columns when
            present (1226 on: geometric 1 SD range around the expected value); otherwise mean ± sd,
            clipped at zero, which is what the 0926 SD meant. All three are null for open models."""
            mean = num(r.get(f"{p}{q}_mean"))
            if is_open:
                return {"mean": mean, "sd": None, "lo": None, "hi": None}
            sd = num(r.get(f"{p}{q}_sd"))
            lo, hi = num(r.get(f"{p}{q}_lo")), num(r.get(f"{p}{q}_hi"))
            if (lo is None or hi is None) and sd is not None and mean is not None:
                lo, hi = max(0.0, mean - sd), mean + sd
            if lo is not None and hi is not None and mean is not None and not lo <= mean <= hi:
                err(f"{nm} [{key}]: {p}{q} range {lo}–{hi} does not contain the estimate {mean}")
            return {"mean": mean, "sd": sd, "lo": lo, "hi": hi}

        def result_block(p):
            """Result object from the plain columns (p='') or the verbosity-adjusted ones (p='vadj_')."""
            ec = [num(r.get(p + k)) for k in ("e_accelerator_wh", "e_host_wh", "e_idle_wh", "e_cooling_wh")]
            cc = [num(r.get(p + k)) for k in ("c_operational_gco2e", "c_embodied_gco2e", "c_construction_gco2e")]
            return {
                "energy_wh": quantity(p, "energy_wh"),
                "carbon_gco2e": quantity(p, "carbon_gco2e"),
                "cost_usd": num(r.get(p + "cost_usd")),
                "energy_components_wh": dict(zip(("accelerator", "host", "idle", "cooling"), ec)),
                "carbon_components_gco2e": dict(zip(("operational", "embodied", "construction"), cc)),
            }, ec, cc

        res, ec, cc = result_block("")

        # --- verbosity adjustment (optional; blank for models without AA verbosity data) ---
        vf = num(r.get("verbosity_factor"))
        if vf is not None:
            if is_open: err(f"{nm} [{key}]: open model must not carry a verbosity adjustment")
            if not 0.05 < vf < 20: err(f"{nm} [{key}]: verbosity_factor {vf} outside plausible range")
            if m["verbosity_factor"] not in (None, vf):
                err(f"{nm}: verbosity_factor differs between workloads")
            m["verbosity_factor"] = vf
            vres, vec, vcc = result_block(VPREFIX)
            ve, vc = vres["energy_wh"]["mean"], vres["carbon_gco2e"]["mean"]
            if ve is None or ve <= 0: err(f"{nm} [{key}]: verbosity-adjusted energy missing or non-positive")
            if vc is None or vc <= 0: err(f"{nm} [{key}]: verbosity-adjusted carbon missing or non-positive")
            if None in vec or None in vcc: err(f"{nm} [{key}]: verbosity-adjusted components missing")
            elif ve and vc:
                if not math.isclose(sum(vec), ve, rel_tol=1e-6, abs_tol=1e-7):
                    err(f"{nm} [{key}]: verbosity-adjusted energy components {sum(vec):.6g} != total {ve:.6g}")
                if not math.isclose(sum(vcc), vc, rel_tol=1e-6, abs_tol=1e-7):
                    err(f"{nm} [{key}]: verbosity-adjusted carbon components {sum(vcc):.6g} != total {vc:.6g}")
            m["results_verbosity_adjusted"][key] = vres
        elif any(num(r.get(VPREFIX + k)) is not None for k in ("energy_wh_mean", "carbon_gco2e_mean")):
            err(f"{nm} [{key}]: verbosity-adjusted values present without a verbosity_factor")
        if is_open:
            sizes, curve = read_curve(r, nm, key)
            if sizes is not None:
                if m["batch_sizes"] is None:
                    m["batch_sizes"] = sizes
                elif m["batch_sizes"] != sizes:
                    err(f"{nm} [{key}]: batch sizes differ between workloads")
                # Measured curve (1.2.0), plus the standard five for older consumers, null where not measured.
                res["batch_curve_measured_wh"] = curve
                at = dict(zip(sizes, curve))
                res["batch_curve_wh"] = [at.get(b) for b in BATCHES]
        models[nm] = m
        m["results"][key] = res

        # --- per-row validation ---
        e, c = res["energy_wh"]["mean"], res["carbon_gco2e"]["mean"]
        if e is None or e <= 0: err(f"{nm} [{key}]: energy missing or non-positive")
        if c is None or c <= 0: err(f"{nm} [{key}]: carbon missing or non-positive")
        if None not in ec and e is not None and not math.isclose(sum(ec), e, rel_tol=1e-6, abs_tol=1e-7):
            err(f"{nm} [{key}]: energy components {sum(ec):.6g} != total {e:.6g}")
        if None not in cc and c is not None and not math.isclose(sum(cc), c, rel_tol=1e-6, abs_tol=1e-7):
            err(f"{nm} [{key}]: carbon components {sum(cc):.6g} != total {c:.6g}")

    ml = list(models.values())

    # --- structural validation ---------------------------------------------
    nwl = len(workloads)
    if nwl != 6: err(f"expected 6 workloads, found {nwl}")
    for m in ml:
        if len(m["results"]) != nwl:
            err(f"{m['name']}: {len(m['results'])} workloads, expected {nwl}")
        if m["estimation_basis"] not in BASES:
            err(f"{m['name']}: unknown estimation_basis '{m['estimation_basis']}'")
        if m["estimation_basis"] == "CLEER proxy estimation":
            if m["confidence"] is None: err(f"{m['name']}: proxy model without confidence")
            if len(m["proxies"]) != 5: err(f"{m['name']}: {len(m['proxies'])} proxies, expected 5")
            w = sum(p["weight"] or 0 for p in m["proxies"])
            if not 0.9 <= w <= 1.1: warn(f"{m['name']}: proxy weights sum to {w:.3f}")
        if m["serving"] == "TPU" and (m["confidence"] is not None or m["proxies"]):
            err(f"{m['name']}: TPU model should carry no confidence and no proxies")
        if m["kind"] == "Open" and any(
                r["energy_wh"]["sd"] is not None or r["carbon_gco2e"]["sd"] is not None
                for r in m["results"].values()):
            err(f"{m['name']}: open model must not publish a standard deviation")
        for f in ("intelligence_index", "release_month"):
            if m[f] in (None, ""): warn(f"{m['name']}: missing {f}")
        if m["verbosity_factor"] is None:
            if m["results_verbosity_adjusted"]: err(f"{m['name']}: adjusted results without a verbosity_factor")
            m["results_verbosity_adjusted"] = None
        elif len(m["results_verbosity_adjusted"]) != nwl:
            err(f"{m['name']}: verbosity adjustment on {len(m['results_verbosity_adjusted'])} workloads, expected {nwl}")

    # --- IP guard on values -------------------------------------------------
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if FORBIDDEN.search(str(k)):
                    err(f"IP GUARD: field '{k}' must not be published")
                walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(ml)

    if errors:
        print(f"BUILD FAILED — {len(errors)} error(s):")
        for e in errors[:40]: print("  -", e)
        if warnings:
            print(f"\n{len(warnings)} warning(s):")
            for w in warnings[:10]: print("  -", w)
        sys.exit(1)

    payload = {
        "schemaVersion": SCHEMA,
        "generatedAt": datetime.date.today().isoformat(),
        "dataUpdated": DATA_UPDATED,
        "methodology": {"engine": ENGINE, "accounting": ACCOUNTING,
                        **({"water": WATER} if WATER else {}),
                        "capability_and_cost_source": "Artificial Analysis",
                        "capability_and_cost_snapshot": AA_SNAPSHOT},
        "uncertainty": UNCERTAINTY,
        "scenario": {"grid": "behind-the-meter gas", "grid_gco2e_per_kwh": 640,
                     "facility": "US-average data center",
                     "note": "One documented scenario. The methodology supports alternatives."},
        "batchSizes": BATCHES,
        "workloads": workloads,
        "models": sorted(ml, key=lambda x: x["name"]),
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    blob = json.dumps(payload, indent=2, ensure_ascii=False)
    with open(os.path.join(OUT_DIR, "models.json"), "w") as f: f.write(blob)
    meta = {"schemaVersion": SCHEMA, "generatedAt": payload["generatedAt"],
            "dataUpdated": DATA_UPDATED,
            "methodology": payload["methodology"], "uncertainty": UNCERTAINTY, "scenario": payload["scenario"],
            "counts": {"models": len(ml),
                       "closed": sum(1 for m in ml if m["kind"] == "Closed"),
                       "open": sum(1 for m in ml if m["kind"] == "Open"),
                       "workloads": nwl,
                       "verbosity_adjusted": sum(1 for m in ml if m["verbosity_factor"] is not None)},
            "sha256": hashlib.sha256(blob.encode()).hexdigest(),
            "license": {"data": "CC BY-NC 4.0", "code": "Apache-2.0", "methodology": "CC BY 4.0"}}
    if RELEASE:
        meta["release"] = RELEASE
    with open(os.path.join(OUT_DIR, "meta.json"), "w") as f: f.write(json.dumps(meta, indent=2))

    # Frozen snapshot of this release, kept alongside the current files.
    if RELEASE:
        snap = os.path.join(OUT_DIR, "releases", RELEASE)
        os.makedirs(snap, exist_ok=True)
        with open(os.path.join(snap, "models.json"), "w") as f: f.write(blob)
        with open(os.path.join(snap, "meta.json"), "w") as f: f.write(json.dumps(meta, indent=2))
        with open(path, newline="", encoding="utf-8-sig") as src, \
                open(os.path.join(snap, "cleer-dashboard-data.csv"), "w", newline="", encoding="utf-8") as dst:
            dst.write(src.read())

    print(f"OK — {len(ml)} models, {nwl} workloads, {len(rows)} rows, "
          f"{meta['counts']['verbosity_adjusted']} with verbosity adjustment")
    print(f"   sha256 {meta['sha256'][:16]}…")
    if warnings:
        print(f"   {len(warnings)} warning(s):")
        for w in warnings[:10]: print("     -", w)


if __name__ == "__main__":
    main()
