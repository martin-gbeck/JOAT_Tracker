from __future__ import annotations

import base64
import json
import mimetypes
from collections import Counter
from pathlib import Path

import streamlit as st


APP_DIR = Path(__file__).resolve().parent
ITEMS_PATH = APP_DIR / "itemsALL.json"
STATS_PATH = APP_DIR / "stats.txt"

SLOT_COUNT = 6
TYPE_ORDER = ["Starter items", "Boots", "Basic items", "Epic items", "Legendary items"]
GRID_COLUMNS = {
    "Starter items": 18,
    "Boots": 18,
    "Basic items": 18,
    "Epic items": 18,
    "Legendary items": 18,
}
BORDER_COLORS = {
    0: "#4b5563",
    1: "#16a34a",
    2: "#2563eb",
    3: "#9333ea",
    4: "#eab308",
}
SORT_OPTIONS = ["Additional stats", "Gold cost", "Name"]
DEFAULT_EXCLUDED_ITEMS = [
    "Chainlaced Crushers",
    "Gunmetal Greaves",
    "Armored Advance",
    "Spellslinger's Shoes",
    "Crimson Lucidity",
    "Swiftmarch",
    "Diadem of Songs",
    "Fimbulwinter",
    "Muramana",
    "Zaz'Zak's Realmspike",
    "Solstice Sleigh",
    "Seraph's Embrace",
    "Bloodsong",
    "Bounty of Worlds",
    "Celestial Opposition",
    "Dream Maker",
    "Gustwalker Hatchling",
    "Mosstomper Seedling",
    "Scorchclaw Pup",
    "Shattered Armguard"
]

ITEM_TILE_SIZE = 44
SELECTED_TILE_SIZE = 40
ITEM_LABEL_HEIGHT = 2.5


@st.cache_data(show_spinner=False)
def load_stats() -> list[str]:
    return [
        line.strip()
        for line in STATS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


@st.cache_data(show_spinner=False)
def load_items() -> dict[str, dict]:
    raw_items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
    for item_name, item_data in raw_items.items():
        item_data["name"] = item_name
        item_data["img_path"] = str((APP_DIR / item_data["img_path"]).resolve())
    return raw_items


def extract_gold_cost(item_data: dict) -> int | None:
    recipe = item_data.get("infobox", {}).get("Recipe", {})
    raw_cost = recipe.get("Cost")
    if raw_cost is None:
        return None
    digits = "".join(char for char in str(raw_cost) if char.isdigit())
    return int(digits) if digits else None


def prepare_items(items: dict[str, dict], canonical_stats: list[str]) -> dict[str, dict]:
    valid_stats = set(canonical_stats)
    prepared: dict[str, dict] = {}
    for item_name, item_data in items.items():
        mapped_stats = [
            stat_name
            for stat_name in item_data.get("stats", [])
            if stat_name in valid_stats
        ]
        prepared[item_name] = {
            **item_data,
            "mapped_stats": mapped_stats,
            "mapped_count": len(mapped_stats),
            "gold_cost": extract_gold_cost(item_data),
        }
    return prepared


def group_items_by_type(items: dict[str, dict]) -> dict[str, list[str]]:
    grouped = {item_type: [] for item_type in TYPE_ORDER}
    for item_name, item_data in items.items():
        grouped.setdefault(item_data.get("type", ""), []).append(item_name)

    for item_names in grouped.values():
        item_names.sort()

    return {item_type: grouped[item_type] for item_type in TYPE_ORDER if grouped.get(item_type)}


def get_sort_key(
    item_name: str,
    items: dict[str, dict],
    selected_stats: set[str],
    selected_items: list[str],
    sort_order: list[str],
) -> tuple:
    item_data = items[item_name]
    is_selected = item_name in selected_items
    additional_stats = incremental_stat_count(item_data, selected_stats, is_selected)
    key_parts: list[object] = []

    for option in sort_order:
        if option == "Additional stats":
            key_parts.extend([-additional_stats, item_name.lower()])
        elif option == "Gold cost":
            gold_cost = item_data.get("gold_cost")
            key_parts.extend([gold_cost if gold_cost is not None else float("inf"), item_name.lower()])
        elif option == "Name":
            key_parts.append(item_name.lower())

    if "Name" not in sort_order:
        key_parts.append(item_name.lower())

    return tuple(key_parts)


@st.cache_data(show_spinner=False)
def image_to_data_uri(image_path: str) -> str:
    path = Path(image_path)
    if not path.exists():
        return ""
    mime_type, _ = mimetypes.guess_type(path.name)
    if not mime_type:
        mime_type = "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


@st.cache_data(show_spinner=False)
def build_item_image_map(items_json: str) -> dict[str, str]:
    items = json.loads(items_json)
    image_map = {}
    for item_name, item_data in items.items():
        image_path = str((APP_DIR / item_data["img_path"]).resolve())
        image_map[item_name] = image_to_data_uri(image_path)
    return image_map


@st.cache_data(show_spinner=False)
def build_item_button_css(items_json: str) -> str:
    items = json.loads(items_json)
    rules = []
    for item_name, item_data in items.items():
        key_slug = "".join(char.lower() if char.isalnum() else "-" for char in item_name).strip("-")
        image_uri = image_to_data_uri(str((APP_DIR / item_data["img_path"]).resolve()))
        rules.append(
            f"""
            .st-key-item-{key_slug} {{
                display: block;
            }}
            .st-key-item-{key_slug} > div {{
                display: block;
            }}
            .st-key-item-{key_slug} button {{
                min-height: 58px;
                height: 58px;
                border-radius: 4px;
                border-width: 3px;
                border-style: solid;
                background-color: #10151e;
                background-position: center;
                background-repeat: no-repeat;
                background-size: cover;
                background-image:
                    linear-gradient(rgba(0, 0, 0, 0.04), rgba(0, 0, 0, 0.04)),
                    url("{image_uri}");
                color: transparent;
                font-size: 0;
                padding: 0;
                transition: transform 0.08s ease, box-shadow 0.08s ease, border-color 0.08s ease;
            }}
            """
        )
    return "\n".join(rules)


def ensure_selection_state() -> None:
    if "selected_items" not in st.session_state:
        st.session_state.selected_items = []


def add_item(item_name: str) -> None:
    selected_items = st.session_state.selected_items
    if item_name in selected_items:
        selected_items.remove(item_name)
        return
    if len(selected_items) < SLOT_COUNT:
        selected_items.append(item_name)


def remove_item(item_name: str) -> None:
    selected_items = st.session_state.selected_items
    if item_name in selected_items:
        selected_items.remove(item_name)


def incremental_stat_count(item_data: dict, selected_stats: set[str], is_selected: bool) -> int:
    if is_selected:
        return 0
    return len(set(item_data["mapped_stats"]) - selected_stats)


def border_color_for_count(stat_count: int) -> str:
    return BORDER_COLORS.get(stat_count, "#f59e0b")


def inject_styles(button_css: str) -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{
            background:
                radial-gradient(circle at top left, rgba(110, 78, 40, 0.24), transparent 28%),
                radial-gradient(circle at top right, rgba(29, 64, 92, 0.25), transparent 26%),
                linear-gradient(180deg, #070b12 0%, #0b111a 100%);
            color: #ece8dc;
        }}
        .block-container {{
            max-width: 1650px;
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }}
        h1, h2, h3 {{
            color: #f6f1e5;
            letter-spacing: 0.01em;
        }}
        .summary-panel {{
            background: rgba(6, 10, 16, 0.72);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 16px;
            padding: 1rem 1rem 0.5rem;
            margin-bottom: 1rem;
        }}
        .stat-cloud {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 0.4rem 1rem;
            margin-top: 0.75rem;
        }}
        .stat-chip {{
            color: #a8afb8;
            font-size: 0.92rem;
        }}
        .stat-chip.active {{
            color: #f2efe7;
        }}
        .legend-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem;
            font-size: 0.9rem;
            color: #bfc6cf;
            margin: 0.75rem 0 0.25rem;
        }}
        .legend-swatch {{
            display: inline-block;
            width: 0.8rem;
            height: 0.8rem;
            border-radius: 999px;
            margin-right: 0.35rem;
            vertical-align: middle;
        }}
        .selected-card {{
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 12px;
            padding: 0.45rem;
            min-width: 86px;
            text-align: center;
        }}
        .selected-card img {{
            width: {SELECTED_TILE_SIZE}px;
            height: {SELECTED_TILE_SIZE}px;
            display: block;
            margin: 0 auto 0.35rem;
            image-rendering: auto;
        }}
        .selected-card-name {{
            font-size: 0.75rem;
            line-height: 1.15;
            color: #d8dde5;
            min-height: 2.1rem;
        }}
        .type-heading {{
            margin-top: 1.35rem;
            margin-bottom: 0.65rem;
            font-size: 1.45rem;
            font-weight: 700;
            color: #f5f0e3;
        }}
        .stButton > button {{
            width: 100%;
        }}
        [class*="st-key-item-"] button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12);
        }}
        [class*="st-key-item-"] button:disabled {{
            opacity: 0.45;
            cursor: not-allowed;
        }}
        .item-name-label {{
            margin-top: 0.3rem;
            min-height: {ITEM_LABEL_HEIGHT}rem;
            font-size: 0.68rem;
            line-height: 1.15;
            text-align: center;
            color: #d8dde5;
            word-break: break-word;
        }}
        .item-grid-button-empty {{
            visibility: hidden;
            height: calc({ITEM_TILE_SIZE}px + {ITEM_LABEL_HEIGHT}rem);
        }}
        div[data-testid="stMetric"] {{
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            padding: 0.4rem 0.8rem;
        }}
        [data-testid="stMetricValue"] {{
            color: #f7d694;
        }}
        {button_css}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_selected_items(selected_items: list[dict], image_map: dict[str, str]) -> None:
    st.markdown("#### Selected Items")
    if not selected_items:
        st.caption("Pick up to six items from the grids below.")
        return

    cols = st.columns(min(len(selected_items), SLOT_COUNT))
    for index, item_data in enumerate(selected_items):
        with cols[index]:
            image_uri = image_map.get(item_data["name"], "")
            st.markdown(
                f"""
                <div class="selected-card">
                    <img src="{image_uri}" alt="{item_data['name']}">
                    <div class="selected-card-name">{item_data['name']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.button(
                "Remove",
                key=f"remove_{item_data['name']}",
                use_container_width=True,
                on_click=remove_item,
                args=(item_data["name"],),
            )


def render_stat_summary(canonical_stats: list[str], stat_counter: Counter) -> None:
    st.markdown('<div class="summary-panel">', unsafe_allow_html=True)
    st.markdown("#### Unique Stats Picked")
    stat_markup = []
    for stat_name in canonical_stats:
        active_class = "active" if stat_counter.get(stat_name, 0) else ""
        count_suffix = f" ({stat_counter[stat_name]})" if stat_counter.get(stat_name, 0) else ""
        stat_markup.append(f'<div class="stat-chip {active_class}">{stat_name}{count_suffix}</div>')
    st.markdown(f'<div class="stat-cloud">{"".join(stat_markup)}</div>', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="legend-row">
            <span><span class="legend-swatch" style="background:#4b5563;"></span>+0 new stats</span>
            <span><span class="legend-swatch" style="background:#16a34a;"></span>+1</span>
            <span><span class="legend-swatch" style="background:#2563eb;"></span>+2</span>
            <span><span class="legend-swatch" style="background:#9333ea;"></span>+3</span>
            <span><span class="legend-swatch" style="background:#eab308;"></span>+4+</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)


def render_item_button(
    item_name: str,
    item_data: dict,
    selected_stats: set[str],
    selected_items: list[str],
    disabled: bool,
) -> None:
    is_selected = item_name in selected_items
    additional_stats = incremental_stat_count(item_data, selected_stats, is_selected)
    border_color = border_color_for_count(additional_stats)

    key_slug = "".join(char.lower() if char.isalnum() else "-" for char in item_name).strip("-")
    help_text = (
        f"{item_name}\n"
        f"Gold cost: {item_data.get('gold_cost', 'Unknown')}\n"
        f"Tracked stats: {', '.join(item_data['mapped_stats']) or 'None'}\n"
        f"Adds {additional_stats} new unique stat(s)."
    )

    selected_css = ""
    if is_selected:
        selected_css = "box-shadow: 0 0 0 2px rgba(255, 236, 179, 0.55);"

    st.markdown(
        f"""
        <style>
        .st-key-item-{key_slug} button {{
            border-color: {border_color};
            {selected_css}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.button(
        item_name,
        key=f"item-{key_slug}",
        help=help_text,
        use_container_width=True,
        disabled=disabled and not is_selected,
        on_click=add_item,
        args=(item_name,),
    )
    st.markdown(f'<div class="item-name-label">{item_name}</div>', unsafe_allow_html=True)


def render_item_grid(
    grouped_items: dict[str, list[str]],
    items: dict[str, dict],
    selected_items: list[str],
    stat_counter: Counter,
    sort_order: list[str],
    excluded_stats: list[str],
    excluded_items: list[str],
) -> None:
    selected_stats = set(stat_counter)
    selection_locked = len(selected_items) >= SLOT_COUNT
    excluded_stats_set = set(excluded_stats)
    excluded_items_set = set(excluded_items)

    for item_type, item_names in grouped_items.items():
        visible_item_names = [
            item_name
            for item_name in item_names
            if item_name not in excluded_items_set
            if not excluded_stats_set.intersection(items[item_name]["mapped_stats"])
        ]
        if not visible_item_names:
            continue
        st.markdown(f'<div class="type-heading">{item_type.replace(" items", "")}</div>', unsafe_allow_html=True)
        sorted_names = sorted(
            visible_item_names,
            key=lambda current_item_name: get_sort_key(
                item_name=current_item_name,
                items=items,
                selected_stats=selected_stats,
                selected_items=selected_items,
                sort_order=sort_order,
            ),
        )
        column_count = GRID_COLUMNS.get(item_type, 10)
        for row_start in range(0, len(sorted_names), column_count):
            row_items = sorted_names[row_start : row_start + column_count]
            cols = st.columns(column_count)
            for col, item_name in zip(cols, row_items):
                with col:
                    render_item_button(
                        item_name=item_name,
                        item_data=items[item_name],
                        selected_stats=selected_stats,
                        selected_items=selected_items,
                        disabled=selection_locked,
                    )
            for col in cols[len(row_items) :]:
                with col:
                    st.markdown('<div class="item-grid-button-empty"></div>', unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Jack of All Trades Calculator", page_icon="🧮", layout="wide")
    ensure_selection_state()

    canonical_stats = load_stats()
    raw_items = load_items()
    items = prepare_items(raw_items, canonical_stats)
    grouped_items = group_items_by_type(items)
    items_json = json.dumps(raw_items, sort_keys=True)
    image_map = build_item_image_map(items_json)
    button_css = build_item_button_css(items_json)

    inject_styles(button_css)

    selected_item_names = [item_name for item_name in st.session_state.selected_items if item_name in items]
    st.title("Jack of All Trades Calculator")

    controls_left, controls_right = st.columns([1, 1])
    with controls_left:
        sort_order = st.multiselect(
            "Order by",
            options=SORT_OPTIONS,
            default=["Additional stats", "Name"],
            help="Choose one or more sort rules. Earlier selections have higher priority.",
        )
    with controls_right:
        excluded_stats = st.multiselect(
            "Exclude stats",
            options=canonical_stats,
            default=[],
            help="Hide all items from the gallery that contain any selected stat.",
        )

    excluded_items = [item_name for item_name in DEFAULT_EXCLUDED_ITEMS if item_name in items]

    selected_item_names = [item_name for item_name in selected_item_names if item_name not in set(excluded_items)]
    st.session_state.selected_items = selected_item_names
    selected_items = [items[item_name] for item_name in selected_item_names]

    stat_counter = Counter()
    for item_data in selected_items:
        stat_counter.update(item_data["mapped_stats"])

    unique_stats_picked = len(stat_counter)
    total_item_contributions = sum(item["mapped_count"] for item in selected_items)
    duplicate_picks = total_item_contributions - unique_stats_picked

    summary_cols = st.columns(4)
    summary_cols[0].metric("Items Selected", len(selected_items))
    summary_cols[1].metric("Unique Stats Picked", unique_stats_picked)
    summary_cols[2].metric("Total Stat Contributions", total_item_contributions)
    summary_cols[3].metric("Duplicate Stat Picks", duplicate_picks)

    top_left, top_right = st.columns([1, 1.5])
    with top_left:
        render_selected_items(selected_items, image_map)
    with top_right:
        render_stat_summary(canonical_stats, stat_counter)

    render_item_grid(
        grouped_items,
        items,
        selected_item_names,
        stat_counter,
        sort_order,
        excluded_stats,
        excluded_items,
    )


if __name__ == "__main__":
    main()
