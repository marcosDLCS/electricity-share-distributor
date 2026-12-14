"""CSS themes, SVG favicon, print pagination, and layout styles for the HTML storytelling report."""

from __future__ import annotations

from typing import Final
from urllib.parse import quote

STORY_FAVICON_SVG: Final[str] = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    "<defs>"
    '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0%" stop-color="#0f172a"/>'
    '<stop offset="100%" stop-color="#065f46"/>'
    "</linearGradient>"
    '<radialGradient id="glow" cx="50%" cy="38%" r="36%">'
    '<stop offset="0%" stop-color="#fbbf24" stop-opacity="0.45"/>'
    '<stop offset="100%" stop-color="#fbbf24" stop-opacity="0"/>'
    "</radialGradient>"
    '<linearGradient id="sun" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0%" stop-color="#fef08a"/>'
    '<stop offset="65%" stop-color="#f59e0b"/>'
    '<stop offset="100%" stop-color="#d97706"/>'
    "</linearGradient>"
    "</defs>"
    '<rect width="64" height="64" rx="16" fill="url(#bg)"/>'
    '<rect x="1.5" y="1.5" width="61" height="61" rx="14.5" fill="none" '
    'stroke="#34d399" stroke-opacity="0.32" stroke-width="1.5"/>'
    '<circle cx="32" cy="24" r="21" fill="url(#glow)"/>'
    '<g stroke="#fcd34d" stroke-width="2.8" stroke-linecap="round">'
    '<line x1="32" y1="6.5" x2="32" y2="10.5"/>'
    '<line x1="18.5" y1="10.5" x2="21.5" y2="13.5"/>'
    '<line x1="45.5" y1="10.5" x2="42.5" y2="13.5"/>'
    '<line x1="11.5" y1="21.5" x2="15.5" y2="22.5"/>'
    '<line x1="52.5" y1="21.5" x2="48.5" y2="22.5"/>'
    "</g>"
    '<circle cx="32" cy="24.5" r="9.5" fill="url(#sun)"/>'
    '<path d="M11 40 L32 25.5 L53 40 L49 40 L49 52 '
    'Q49 55.5 45.5 55.5 L18.5 55.5 Q15 55.5 15 52 L15 40 Z" fill="#0b1f2a"/>'
    '<path d="M10 40 L32 25 L54 40" fill="none" stroke="#f8fafc" '
    'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
    '<g stroke="#a7f3d0" stroke-width="2.2" stroke-linecap="round" stroke-opacity="0.88">'
    '<line x1="32" y1="36.5" x2="21.5" y2="48"/>'
    '<line x1="32" y1="36.5" x2="32" y2="48"/>'
    '<line x1="32" y1="36.5" x2="42.5" y2="48"/>'
    "</g>"
    '<circle cx="32" cy="36.5" r="2.8" fill="#fde047"/>'
    '<circle cx="21.5" cy="48" r="3.7" fill="#38bdf8"/>'
    '<circle cx="32" cy="48" r="4.1" fill="#34d399"/>'
    '<circle cx="42.5" cy="48" r="3.7" fill="#fbbf24"/>'
    "</svg>"
)

STORY_FAVICON_DATA_URI: Final[str] = "data:image/svg+xml," + quote(STORY_FAVICON_SVG, safe="")

STORY_CSS_STYLES: Final[str] = """
        :root {
            font-size: 16px;
            --bg-base: #fafaf7;
            --bg-surface: #ffffff;
            --bg-subtle: #f3f1ea;
            --bg-card: #ffffff;
            --bg-card-hover: #f8fafc;
            --border-subtle: #e2e8f0;
            --border-strong: #cbd5e1;
            --text-main: #0f172a;
            --text-muted: #334155;
            --text-dim: #475569;
            --accent-solar: #9a3412;
            --accent-demand: #0369a1;
            --accent-sc: #047857;
            --accent-purple: #6d28d9;
            --accent-danger: #b91c1c;
            --focus-ring: 0 0 0 3px rgba(3, 105, 161, 0.5);
            --shadow-card: 0 4px 20px -4px rgba(15, 23, 42, 0.08);
            --radius-sm: 8px;
            --radius-md: 12px;
            --radius-lg: 16px;
            --radius-xl: 20px;
            --font-sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            --font-mono: 'SFMono-Regular', ui-monospace, Menlo, Consolas, monospace;
        }
        [data-font-scale="sm"] { font-size: 14.5px; }
        [data-font-scale="md"] { font-size: 16px; }
        [data-font-scale="lg"] { font-size: 18.5px; }
        [data-font-scale="xl"] { font-size: 21px; }

        [data-theme="dark"] {
            --bg-base: #0b1120;
            --bg-surface: #111827;
            --bg-subtle: #1e293b;
            --bg-card: rgba(17, 24, 39, 0.92);
            --bg-card-hover: #1e293b;
            --border-subtle: rgba(148, 163, 184, 0.2);
            --border-strong: rgba(148, 163, 184, 0.35);
            --text-main: #f8fafc;
            --text-muted: #cbd5e1;
            --text-dim: #cbd5e1;
            --accent-solar: #fbbf24;
            --accent-demand: #38bdf8;
            --accent-sc: #34d399;
            --accent-purple: #a78bfa;
            --accent-danger: #f87171;
            --shadow-card: 0 10px 30px -8px rgba(0, 0, 0, 0.45);
        }
        [data-theme="dark"] .nav-pill[aria-current="location"] {
            background: #047857;
            color: #ffffff;
        }
        [data-theme="dark"] .btn-seg.active {
            background: #0369a1;
            color: #ffffff;
        }

        [data-theme="high-contrast"] {
            --bg-base: #000000;
            --bg-surface: #0a0a0a;
            --bg-subtle: #141414;
            --bg-card: #0a0a0a;
            --bg-card-hover: #1a1a1a;
            --border-subtle: #ffffff;
            --border-strong: #ffffff;
            --text-main: #ffffff;
            --text-muted: #f1f5f9;
            --text-dim: #e2e8f0;
            --accent-solar: #ffd43b;
            --accent-demand: #38bdf8;
            --accent-sc: #4ade80;
            --accent-purple: #e879f9;
            --focus-ring: 0 0 0 3px #ffd43b;
            --shadow-card: none;
        }
        [data-theme="high-contrast"] .story-section,
        [data-theme="high-contrast"] .glossary-card,
        [data-theme="high-contrast"] .spot-card,
        [data-theme="high-contrast"] .insight-card,
        [data-theme="high-contrast"] .impact-card,
        [data-theme="high-contrast"] .fz-step-card,
        [data-theme="high-contrast"] .sky-breakdown-card,
        [data-theme="high-contrast"] .chart-data-details {
            border-width: 2px;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }
        html { scroll-behavior: smooth; }
        @media (prefers-reduced-motion: reduce) {
            html { scroll-behavior: auto; }
            *, *::before, *::after {
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }
        }

        body {
            font-family: var(--font-sans);
            background: var(--bg-base);
            color: var(--text-main);
            line-height: 1.6;
            padding-bottom: 4rem;
        }

        :focus-visible { outline: none; box-shadow: var(--focus-ring); }

        .skip-link {
            position: absolute;
            left: -9999px;
            top: 8px;
            z-index: 2000;
            background: var(--accent-demand);
            color: #ffffff;
            font-weight: 700;
            padding: 0.65rem 1rem;
            border-radius: var(--radius-sm);
            text-decoration: none;
        }
        .skip-link:focus { left: 12px; }

        #reading-progress {
            position: fixed;
            top: 0;
            left: 0;
            height: 4px;
            width: 0%;
            z-index: 1500;
            background: linear-gradient(90deg, var(--accent-solar), var(--accent-demand), var(--accent-sc));
        }

        /* Sticky Chapter & Accessibility Toolbar */
        .story-nav {
            position: sticky;
            top: 0;
            z-index: 1000;
            background: var(--bg-surface);
            border-bottom: 1px solid var(--border-subtle);
            box-shadow: 0 2px 12px rgba(15, 23, 42, 0.06);
        }
        .nav-inner {
            max-width: 1200px;
            margin: 0 auto;
            padding: 0.65rem 1.25rem;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }
        .chapter-links {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
        }
        .nav-pill {
            text-decoration: none;
            color: var(--text-muted);
            font-size: 0.8rem;
            font-weight: 600;
            padding: 0.35rem 0.65rem;
            border-radius: 999px;
            border: 1px solid transparent;
            transition: background 0.15s, color 0.15s;
        }
        .nav-pill:hover { background: var(--bg-subtle); color: var(--text-main); }
        .nav-pill[aria-current="location"] {
            background: var(--accent-sc);
            color: #ffffff;
        }
        [data-theme="high-contrast"] .nav-pill[aria-current="location"] {
            background: #ffd43b;
            color: #000000;
        }

        .controls-group {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
        }
        .seg-group {
            display: inline-flex;
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-sm);
            padding: 2px;
            gap: 2px;
        }
        .btn-seg, .btn-tool {
            border: none;
            background: transparent;
            color: var(--text-muted);
            font-size: 0.78rem;
            font-weight: 700;
            padding: 0.32rem 0.58rem;
            border-radius: 6px;
            cursor: pointer;
        }
        .btn-seg:hover, .btn-tool:hover { color: var(--text-main); background: var(--bg-card-hover); }
        .btn-seg.active { background: var(--accent-demand); color: #ffffff; }
        [data-theme="high-contrast"] .btn-seg.active { background: #ffd43b; color: #000000; }
        .btn-tool {
            border: 1px solid var(--border-subtle);
            background: var(--bg-surface);
            color: var(--text-main);
        }

        .container { max-width: 1160px; margin: 0 auto; padding: 1.75rem 1.25rem 0; }

        /* Hero */
        .story-hero {
            background: linear-gradient(135deg, rgba(217, 119, 6, 0.08) 0%, rgba(2, 132, 199, 0.08) 60%, rgba(5, 150, 105, 0.08) 100%), var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            padding: 2.2rem 2rem;
            margin-bottom: 2rem;
            box-shadow: var(--shadow-card);
        }
        .hero-eyebrow {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--accent-solar);
            margin-bottom: 0.45rem;
        }
        .story-hero h1 {
            font-size: 2rem;
            font-weight: 800;
            line-height: 1.2;
            letter-spacing: -0.02em;
            margin-bottom: 0.65rem;
        }
        .hero-sub {
            font-size: 1.02rem;
            color: var(--text-muted);
            max-width: 78ch;
        }
        .badge {
            display: inline-flex;
            align-items: center;
            padding: 0.28rem 0.72rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            color: var(--text-muted);
        }
        .badge-ted { color: var(--accent-demand); border-color: rgba(2, 132, 199, 0.4); }
        .badge-mode { color: var(--accent-sc); border-color: rgba(5, 150, 105, 0.4); }

        /* Story Sections */
        .story-section {
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-xl);
            padding: 2rem;
            margin-bottom: 2rem;
            box-shadow: var(--shadow-card);
            scroll-margin-top: 4.5rem;
        }
        .chapter-head { margin-bottom: 1.35rem; }
        .chapter-badge {
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            padding: 0.2rem 0.6rem;
            border-radius: 6px;
            background: var(--bg-subtle);
            color: var(--accent-demand);
            margin-bottom: 0.45rem;
        }
        .chapter-title { font-size: 1.45rem; font-weight: 800; letter-spacing: -0.015em; margin-bottom: 0.45rem; }
        .chapter-intro { color: var(--text-muted); max-width: 78ch; font-size: 0.96rem; }
        .sub-title { font-size: 1.12rem; font-weight: 700; margin-bottom: 0.85rem; }
        .sub-desc { font-size: 0.88rem; color: var(--text-muted); margin-bottom: 0.75rem; }
        .subsection { margin-top: 1.85rem; padding-top: 1.6rem; border-top: 1px solid var(--border-subtle); }

        /* Callouts & Diagrams */
        .callout {
            display: flex;
            align-items: flex-start;
            gap: 0.9rem;
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            border-left: 4px solid var(--accent-demand);
            border-radius: var(--radius-md);
            padding: 1rem 1.2rem;
            margin-top: 1.25rem;
            font-size: 0.9rem;
            color: var(--text-muted);
        }
        .callout.callout-solar { border-left-color: var(--accent-solar); }
        .callout.callout-sc { border-left-color: var(--accent-sc); }
        .callout h3 { font-size: 0.98rem; color: var(--text-main); margin-bottom: 0.25rem; }
        .fake-zero-box {
            margin-top: 1.5rem;
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-lg);
            padding: 1.4rem 1.5rem;
        }
        .fake-zero-head p { font-size: 0.92rem; color: var(--text-muted); max-width: 78ch; }
        .recovered-pill-banner {
            display: inline-flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
            margin-top: 0.85rem;
            padding: 0.45rem 0.9rem;
            border-radius: var(--radius-sm);
            background: rgba(5, 150, 105, 0.14);
            border: 1px solid rgba(5, 150, 105, 0.35);
            color: var(--accent-sc);
            font-size: 0.88rem;
            font-weight: 700;
        }
        .fake-zero-steps {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 0.9rem;
            margin-top: 1.1rem;
        }
        .fz-step-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-top: 3px solid var(--accent-demand);
            border-radius: var(--radius-md);
            padding: 0.9rem 1rem;
        }
        .fz-step-card.step-solar { border-top-color: var(--accent-solar); }
        .fz-step-card.step-sc { border-top-color: var(--accent-sc); }
        .fz-step-card h4 { font-size: 0.88rem; font-weight: 800; color: var(--text-main); margin-bottom: 0.35rem; }
        .fz-step-card p { font-size: 0.84rem; color: var(--text-muted); line-height: 1.5; }
        .fake-zero-diagram-wrap {
            margin-top: 1.15rem;
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.75rem;
        }
        .fz-zone { stroke-width: 1.4; stroke-dasharray: 5 4; }
        .fz-zone-home { fill: rgba(5, 150, 105, 0.04); stroke: rgba(5, 150, 105, 0.35); }
        .fz-zone-grid { fill: rgba(2, 132, 199, 0.04); stroke: rgba(2, 132, 199, 0.35); }
        .fz-zone-lbl { font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; fill: var(--text-dim); font-family: var(--font-sans); }
        .fz-box-panels { fill: rgba(217, 119, 6, 0.11); stroke: var(--accent-solar); stroke-width: 1.8; }
        .fz-box-primary { fill: rgba(5, 150, 105, 0.11); stroke: var(--accent-sc); stroke-width: 1.8; }
        .fz-box-meter { fill: rgba(2, 132, 199, 0.1); stroke: var(--accent-demand); stroke-width: 1.8; }
        .fz-box-title { font-size: 12.5px; font-weight: 800; fill: var(--text-main); font-family: var(--font-sans); }
        .fz-box-sub { font-size: 10.5px; fill: var(--text-muted); font-family: var(--font-sans); }
        .fz-box-sub-sc { font-size: 11px; font-weight: 700; fill: var(--accent-sc); font-family: var(--font-sans); }
        .fz-pill-solar-bg { fill: rgba(217, 119, 6, 0.18); stroke: var(--accent-solar); stroke-width: 1; }
        .fz-pill-solar { font-size: 11px; font-weight: 800; fill: var(--accent-solar); font-family: var(--font-sans); }
        .fz-flow-pill-sc { fill: var(--bg-surface); stroke: var(--accent-sc); stroke-width: 1.5; }
        .fz-flow-txt-sc { font-size: 11px; font-weight: 800; fill: var(--accent-sc); font-family: var(--font-sans); }
        .fz-flow-pill-exp { fill: var(--bg-surface); stroke: var(--accent-demand); stroke-width: 1.5; }
        .fz-flow-txt-exp { font-size: 11px; font-weight: 800; fill: var(--accent-demand); font-family: var(--font-sans); }
        .fz-pill-alert-bg { fill: rgba(220, 38, 38, 0.14); stroke: #dc2626; stroke-width: 1.2; }
        .fz-pill-alert { font-size: 11px; font-weight: 800; fill: #dc2626; font-family: var(--font-sans); }
        [data-theme="dark"] .fz-pill-alert, [data-theme="high-contrast"] .fz-pill-alert { fill: #fca5a5; }
        [data-theme="dark"] .fz-pill-alert-bg, [data-theme="high-contrast"] .fz-pill-alert-bg { stroke: #f87171; }
        .fz-note-dim { font-size: 10.5px; font-weight: 600; fill: var(--text-dim); font-family: var(--font-sans); }

        /* Controls & Interactive Chart Toolbars */
        .chart-card-box {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-lg);
            padding: 1.25rem 1.35rem;
            margin-top: 1.15rem;
        }
        .chart-controls-row {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.85rem;
            margin-bottom: 0.9rem;
        }
        .subcontrols-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.65rem;
            padding: 0.7rem 0.9rem;
            background: var(--bg-subtle);
            border-radius: var(--radius-md);
            margin-bottom: 1rem;
            font-size: 0.84rem;
        }
        .pill-btn {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            border: 1px solid var(--border-strong);
            background: var(--bg-surface);
            color: var(--text-main);
            padding: 0.36rem 0.75rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
            cursor: pointer;
        }
        .pill-btn:hover { background: var(--bg-card-hover); }
        .pill-btn.active {
            background: var(--accent-demand);
            color: #ffffff;
            border-color: var(--accent-demand);
        }
        [data-theme="high-contrast"] .pill-btn.active {
            background: #ffd43b;
            color: #000000;
            border-color: #ffd43b;
        }
        .pill-btn:disabled { opacity: 0.42; cursor: not-allowed; }
        .select-input {
            padding: 0.38rem 0.7rem;
            border-radius: var(--radius-sm);
            border: 1px solid var(--border-strong);
            background: var(--bg-surface);
            color: var(--text-main);
            font-size: 0.84rem;
            font-weight: 600;
        }
        .checkbox-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.32rem 0.72rem;
            border-radius: 999px;
            border: 1px solid var(--border-strong);
            background: var(--bg-surface);
            font-size: 0.82rem;
            font-weight: 600;
            cursor: pointer;
        }
        .chart-legend {
            display: flex;
            flex-wrap: wrap;
            gap: 0.85rem 1.25rem;
            font-size: 0.82rem;
            color: var(--text-muted);
            margin-top: 0.75rem;
        }
        .legend-item { display: inline-flex; align-items: center; gap: 0.4rem; font-weight: 600; }
        .legend-swatch { width: 16px; height: 4px; border-radius: 2px; display: inline-block; }
        .legend-bar-swatch { width: 14px; height: 10px; border-radius: 3px; display: inline-block; }
        .monthly-balance-legend { margin-top: 0; margin-bottom: 0.75rem; }
        .chart-stats-strip {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            gap: 0.75rem;
            margin-top: 1rem;
            padding-top: 1rem;
            border-top: 1px solid var(--border-subtle);
        }
        .stat-chip {
            background: var(--bg-subtle);
            border-radius: var(--radius-sm);
            padding: 0.65rem 0.85rem;
        }
        .stat-chip-label { font-size: 0.74rem; color: var(--text-dim); font-weight: 700; text-transform: uppercase; }
        .stat-chip-val { font-size: 1.05rem; font-weight: 800; margin-top: 0.1rem; }
        .stat-chip-sub { font-size: 0.76rem; color: var(--text-muted); margin-top: 0.15rem; font-weight: 600; }

        /* Weather Sky Breakdown & Weather-Energy Insights */
        .sky-breakdown-card {
            margin-top: 1rem;
            padding: 0.9rem 1rem;
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
        }
        .sky-breakdown-head {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.84rem;
            font-weight: 700;
            margin-bottom: 0.55rem;
        }
        .sky-stacked-bar {
            width: 100%;
            height: 16px;
            border-radius: 999px;
            overflow: hidden;
            display: flex;
            background: var(--border-subtle);
        }
        .sky-bar-seg { height: 100%; }
        .sky-counts-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem 1.15rem;
            margin-top: 0.6rem;
            font-size: 0.8rem;
            color: var(--text-muted);
            font-weight: 600;
        }
        .weather-insights-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 1rem;
            margin-top: 1.25rem;
        }
        .insight-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-left: 4px solid var(--accent-demand);
            border-radius: var(--radius-md);
            padding: 1.05rem 1.2rem;
        }
        .insight-card.insight-solar { border-left-color: var(--accent-solar); }
        .insight-card h3 { font-size: 0.96rem; font-weight: 800; margin-bottom: 0.4rem; }
        .insight-card p { font-size: 0.88rem; color: var(--text-muted); line-height: 1.55; }
        .insight-card p + p { margin-top: 0.4rem; }

        /* Neighbour Impact Equivalences */
        .impact-strip {
            margin-top: 1rem;
            padding-top: 1rem;
            border-top: 1px dashed var(--border-subtle);
        }
        .impact-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 0.75rem;
        }
        .impact-chip {
            background: linear-gradient(135deg, rgba(5, 150, 105, 0.08), rgba(217, 119, 6, 0.08)), var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.75rem 0.9rem;
        }
        .impact-val { font-size: 1.18rem; font-weight: 800; color: var(--accent-sc); margin-top: 0.15rem; }
        .impact-note { font-size: 0.76rem; color: var(--text-dim); margin-top: 0.55rem; }
        .prev-impact-note {
            margin-top: 0.85rem;
            padding: 0.75rem 1rem;
            border-radius: var(--radius-md);
            background: rgba(5, 150, 105, 0.1);
            border: 1px solid rgba(5, 150, 105, 0.3);
            font-size: 0.88rem;
            color: var(--text-main);
        }
        @keyframes cardFlash {
            0% { box-shadow: 0 0 0 4px rgba(2, 132, 199, 0.55); border-color: var(--accent-demand); }
            100% { box-shadow: var(--shadow-card); border-color: var(--border-subtle); }
        }
        .chart-flash { animation: cardFlash 1.4s ease-out; }

        /* SVG Styling */
        .chart-container { width: 100%; position: relative; }
        .chart-svg { width: 100%; height: auto; overflow: visible; display: block; }
        .grid-line { stroke: var(--border-subtle); stroke-dasharray: 3 3; stroke-width: 1; }
        .axis-label, .x-label { font-size: 11px; fill: var(--text-dim); font-family: var(--font-sans); }
        .x-label { font-weight: 600; fill: var(--text-muted); }
        .chart-col { cursor: pointer; }
        .hover-bg { fill: transparent; }
        .chart-col:hover .hover-bg,
        .chart-col:focus .hover-bg,
        .chart-col.is-synced-hover .hover-bg { fill: rgba(3, 105, 161, 0.12); }
        .crosshair-line { stroke: var(--accent-demand); stroke-width: 1.5; stroke-dasharray: 4 3; opacity: 0; pointer-events: none; }
        .chart-col:hover .crosshair-line,
        .chart-col:focus .crosshair-line,
        .chart-col.is-synced-hover .crosshair-line { opacity: 0.85; }
        .chart-pt { transition: stroke-width 0.14s ease, filter 0.14s ease; pointer-events: none; }
        .chart-pt.is-synced-hover { stroke-width: 3.4px; filter: drop-shadow(0 0 4px rgba(3, 105, 161, 0.55)); }
        .share-seg { transition: fill-opacity 0.16s ease; }
        .share-seg-lbl { font-size: 10px; font-weight: 700; fill: #ffffff; pointer-events: none; font-family: var(--font-sans); }
        .legend-btn {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            border: 1px solid var(--border-subtle);
            background: var(--bg-subtle);
            color: var(--text-main);
            border-radius: 999px;
            padding: 0.28rem 0.68rem;
            font-size: 0.8rem;
            font-weight: 600;
            font-family: inherit;
            cursor: pointer;
            transition: opacity 0.15s, border-color 0.15s, background 0.15s;
        }
        .legend-btn:hover { background: var(--bg-card-hover); border-color: var(--border-strong); }
        .legend-btn.is-active { border-color: var(--accent-demand); background: var(--bg-surface); box-shadow: 0 0 0 1px var(--accent-demand); }
        .legend-btn.is-dimmed { opacity: 0.45; }
        .impact-partial-badge {
            display: inline-flex;
            align-items: center;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            background: rgba(154, 52, 18, 0.12);
            color: var(--accent-solar);
            border: 1px solid rgba(154, 52, 18, 0.32);
        }
        [data-theme="dark"] .impact-partial-badge {
            background: rgba(251, 191, 36, 0.14);
            border-color: rgba(251, 191, 36, 0.38);
        }
        [data-theme="high-contrast"] .impact-partial-badge {
            background: #141414;
            border-color: #ffd43b;
        }

        /* Chapter 5 Environmental & Real-World Impact Cards */
        .impact-cards-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
            gap: 1rem;
            margin-top: 1.1rem;
        }
        .impact-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-top: 4px solid var(--accent-sc);
            border-radius: var(--radius-md);
            padding: 1.15rem 1.2rem;
            display: flex;
            flex-direction: column;
            gap: 0.45rem;
            box-shadow: var(--shadow-card);
        }
        .impact-card.impact-solar { border-top-color: var(--accent-solar); }
        .impact-card.impact-demand { border-top-color: var(--accent-demand); }
        .impact-card-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
            font-size: 0.8rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: var(--text-dim);
        }
        .impact-year-pill {
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.14rem 0.5rem;
            border-radius: 999px;
            background: var(--bg-subtle);
            color: var(--text-muted);
            border: 1px solid var(--border-subtle);
        }
        .impact-card-val {
            font-size: 1.55rem;
            font-weight: 800;
            color: var(--accent-sc);
            line-height: 1.2;
        }
        .impact-card.impact-solar .impact-card-val { color: var(--accent-solar); }
        .impact-card.impact-demand .impact-card-val { color: var(--accent-demand); }
        .impact-card-desc {
            font-size: 0.87rem;
            color: var(--text-muted);
            flex: 1;
        }
        .impact-card-method {
            margin-top: 0.35rem;
            padding: 0.55rem 0.7rem;
            border-radius: var(--radius-sm);
            background: var(--bg-subtle);
            border: 1px solid var(--border-subtle);
            font-size: 0.77rem;
            color: var(--text-dim);
            line-height: 1.4;
        }

        /* Accessible Collapsible Data Tables & Pattern Legend Swatches */
        .legend-svg-swatch { vertical-align: middle; flex-shrink: 0; }
        .chart-data-details {
            margin-top: 0.9rem;
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-sm);
            background: var(--bg-subtle);
        }
        .chart-data-details summary {
            cursor: pointer;
            padding: 0.5rem 0.85rem;
            font-size: 0.82rem;
            font-weight: 700;
            color: var(--accent-demand);
            user-select: none;
        }
        .chart-data-details summary:hover { text-decoration: underline; }
        .chart-data-details[open] summary {
            border-bottom: 1px solid var(--border-subtle);
            background: var(--bg-surface);
            border-radius: var(--radius-sm) var(--radius-sm) 0 0;
        }
        .chart-data-details .table-wrap { margin-top: 0; border: none; border-radius: 0; }
        .chart-data-details th, .chart-data-details td { font-size: 0.78rem; padding: 0.42rem 0.6rem; }

        /* Spotlight & 4-Way Progression */
        .spotlight-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; }
        .spotlight-grid.single-season { grid-template-columns: 1fr; }
        @media (max-width: 768px) { .spotlight-grid { grid-template-columns: 1fr; } }
        .spot-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-lg);
            padding: 1.25rem;
        }
        .spot-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.85rem; }
        .spot-season { font-weight: 800; font-size: 1rem; }
        .spot-month { font-size: 0.85rem; font-weight: 700; color: var(--accent-demand); }
        .spot-metrics {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.5rem;
            padding: 0.65rem 0.75rem;
            background: var(--bg-subtle);
            border-radius: var(--radius-sm);
            margin-bottom: 0.9rem;
            font-size: 0.8rem;
        }
        .spot-metrics strong { display: block; font-size: 0.92rem; }
        .spot-bar-row { margin-bottom: 0.55rem; }
        .spot-bar-head { display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 0.2rem; }
        .spot-track { width: 100%; height: 9px; background: var(--bg-subtle); border-radius: 999px; overflow: hidden; }
        .spot-fill { height: 100%; border-radius: 999px; }
        .spotlight-note { margin-top: 0.9rem; font-size: 0.9rem; color: var(--text-muted); }

        .section-hourly-prevision {
            margin-top: 1.85rem;
            padding: 1.5rem;
            background: linear-gradient(135deg, rgba(2, 132, 199, 0.06) 0%, rgba(5, 150, 105, 0.06) 100%), var(--bg-surface);
            border: 1px solid var(--border-strong);
            border-radius: var(--radius-lg);
        }
        .title-with-pill { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; margin-bottom: 0.35rem; }
        .hourly-kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.9rem;
            margin: 1.15rem 0 0.9rem;
        }
        @media (max-width: 960px) { .hourly-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
        @media (max-width: 560px) { .hourly-kpi-grid { grid-template-columns: 1fr; } }
        .hourly-uplift-banner {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.9rem 1.15rem;
            margin-bottom: 1.15rem;
            border-radius: var(--radius-md);
            background: var(--bg-surface);
            border: 1px solid var(--accent-demand);
        }
        .hourly-uplift-metrics {
            display: flex;
            align-items: center;
            gap: 0.65rem;
        }
        .hourly-uplift-metrics .hourly-kpi-val { margin: 0; font-size: 1.35rem; }
        .hourly-kpi-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 1rem 1.1rem;
        }
        .card-highlight { border-color: var(--accent-solar); }
        .hourly-kpi-label { font-size: 0.75rem; font-weight: 700; text-transform: uppercase; color: var(--text-muted); display: block; }
        .hourly-kpi-val { font-size: 1.4rem; font-weight: 800; margin: 0.25rem 0; }
        .hourly-kpi-sub { font-size: 0.79rem; color: var(--text-muted); }
        .pill-uplift { background: rgba(217, 119, 6, 0.16); color: var(--accent-solar); padding: 0.1rem 0.4rem; border-radius: 4px; font-weight: 700; }
        .pill-uplift-green { background: rgba(5, 150, 105, 0.16); color: var(--accent-sc); padding: 0.1rem 0.4rem; border-radius: 4px; font-weight: 700; }
        .pill-fortnight, .pill-cyan { background: rgba(2, 132, 199, 0.16); color: var(--accent-demand); padding: 0.1rem 0.4rem; border-radius: 4px; font-weight: 700; }
        .pill-dim { background: var(--bg-subtle); color: var(--text-dim); padding: 0.1rem 0.4rem; border-radius: 4px; font-weight: 700; }

        .comparison-bar-container {
            background: var(--bg-subtle);
            border-radius: var(--radius-md);
            padding: 1.1rem 1.25rem;
        }
        .comp-bar-row { margin-bottom: 0.95rem; }
        .comp-bar-row:last-child { margin-bottom: 0; }
        .comp-bar-meta { display: flex; justify-content: space-between; font-size: 0.84rem; margin-bottom: 0.35rem; font-weight: 600; }
        .comp-bar-track { width: 100%; height: 14px; background: var(--border-subtle); border-radius: 999px; display: flex; overflow: hidden; }
        .fill-single { height: 100%; background: #64748b; }
        .fill-monthly { height: 100%; background: var(--accent-sc); }
        .fill-fortnight { height: 100%; background: var(--accent-demand); }
        .fill-uplift { height: 100%; background: repeating-linear-gradient(45deg, #f59e0b, #f59e0b 8px, #d97706 8px, #d97706 16px); }

        /* Tables & Chapter 1 Interactive Service Links */
        .table-wrap { overflow-x: auto; }
        table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
        th {
            padding: 0.7rem 0.6rem;
            font-weight: 700;
            color: var(--text-dim);
            border-bottom: 2px solid var(--border-subtle);
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            text-align: left;
        }
        td { padding: 0.65rem 0.6rem; border-bottom: 1px solid var(--border-subtle); vertical-align: middle; }
        tfoot td {
            padding: 0.75rem 0.6rem;
            font-weight: 700;
            border-top: 2px solid var(--border-strong);
            border-bottom: none;
            background: var(--bg-subtle);
        }
        .num, .text-right { text-align: right; font-variant-numeric: tabular-nums; }
        .font-bold { font-weight: 700; }
        .muted { color: var(--text-dim); }
        .color-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 0.45rem; vertical-align: middle; }
        .cups-jump-btn {
            display: inline-flex;
            align-items: center;
            gap: 0.15rem;
            background: transparent;
            border: 1px solid transparent;
            border-radius: 6px;
            padding: 0.2rem 0.45rem;
            margin-left: -0.45rem;
            color: var(--text-main);
            font-family: inherit;
            font-size: inherit;
            cursor: pointer;
            text-align: left;
            transition: background 0.15s, border-color 0.15s, color 0.15s;
        }
        .cups-jump-btn:hover {
            background: var(--bg-subtle);
            border-color: var(--border-strong);
            color: var(--accent-demand);
        }
        .jump-arrow { font-size: 0.82em; color: var(--accent-demand); opacity: 0.8; }
        .primary-sun { margin-left: 0.3rem; font-size: 0.9em; vertical-align: baseline; }
        .table-footnote { margin-top: 0.5rem; font-size: 0.82rem; color: var(--text-dim); }
        .cups-full, .cups-id { font-family: var(--font-mono); font-size: 0.79rem; color: var(--text-muted); }
        .mini-track { width: 100%; height: 6px; background: var(--bg-subtle); border-radius: 999px; overflow: hidden; margin-top: 0.25rem; }
        .mini-fill { height: 100%; border-radius: 999px; }
        .total-val { color: var(--accent-sc); font-family: var(--font-mono); }
        .total-label { font-weight: 800; color: var(--text-main); }

        /* Glossary */
        .glossary-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 1rem;
            margin-top: 1.15rem;
        }
        .glossary-card {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 1.1rem 1.2rem;
            display: flex;
            flex-direction: column;
        }
        .glossary-card h3 { font-size: 0.96rem; font-weight: 700; color: var(--accent-demand); margin-bottom: 0.35rem; }
        .glossary-card p { font-size: 0.87rem; color: var(--text-muted); flex: 1; }
        .glossary-link {
            display: inline-flex;
            align-items: center;
            gap: 0.25rem;
            margin-top: 0.65rem;
            font-size: 0.81rem;
            font-weight: 600;
            color: var(--accent-demand);
            text-decoration: none;
            align-self: flex-start;
        }
        .glossary-link:hover, .glossary-link:focus-visible { text-decoration: underline; }

        .text-amber { color: var(--accent-solar); }
        .text-cyan { color: var(--accent-demand); }
        .text-emerald { color: var(--accent-sc); }
        .text-purple { color: var(--accent-purple); }
        .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; }

        /* Tooltip */
        #tooltip {
            position: fixed;
            display: none;
            background: #0f172a;
            color: #ffffff;
            border: 1px solid rgba(255, 255, 255, 0.22);
            border-radius: var(--radius-md);
            padding: 0.75rem 0.95rem;
            font-size: 0.82rem;
            box-shadow: 0 12px 30px rgba(0, 0, 0, 0.35);
            pointer-events: none;
            z-index: 2000;
            max-width: 310px;
        }
        [data-theme="dark"] #tooltip {
            background: #1e293b;
            border-color: rgba(148, 163, 184, 0.35);
        }

        footer { margin-top: 2.5rem; text-align: center; color: var(--text-dim); font-size: 0.84rem; }

        @page {
            size: A4 portrait;
            margin: 12mm 10mm;
        }
        @media print {
            body { background: #ffffff !important; color: #000000 !important; padding: 0; }
            .story-nav, #reading-progress, .skip-link, .controls-group, #tooltip,
            .chart-controls-row, .subcontrols-bar, .cups-jump-btn .jump-arrow { display: none !important; }
            .container { max-width: 100%; padding: 0; }
            .story-section, .story-hero, .impact-card,
            .chart-card-box, .spotlight-grid, .hourly-kpi-grid, .hourly-uplift-banner, .glossary-card,
            .fake-zero-box, .chart-data-details {
                box-shadow: none !important;
                border: 1px solid #cbd5e1 !important;
                background: #ffffff !important;
                break-inside: avoid;
                page-break-inside: avoid;
            }
            h1, h2, h3, .chapter-head {
                break-after: avoid;
                page-break-after: avoid;
            }
        }
"""
