"""Decide whether a Shopify product is roasted coffee beans, and pull out shopper-facing attributes.

Rules only look at the product's *own* labelling (title, product_type, tags, option names) because
descriptions routinely mention coffee on mugs and grinders. English and French are both covered.
"""

import re
import unicodedata
from dataclasses import dataclass, field


def fold(text: str) -> str:
    """Lowercase and strip accents so 'Café Décaféiné' matches 'cafe decafeine'."""
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _rx(*words: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z])(?:" + "|".join(words) + r")(?![a-z])")


# Ordered: the first category whose pattern matches the title/product_type wins.
EXCLUDE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("gift_card", _rx("gift ?cards?", "cartes?[- ]cadeaux?", "e-?gift", "gift certificate")),
    ("subscription", _rx("subscriptions?", "abonnements?", "coffee club", "club", "subscribe")),
    ("green_coffee", _rx("green coffee", "green beans?", "raw green", "cafe vert", "unroasted")),
    ("pods", _rx("pods?", "capsules?", "nespresso", "k-?cups?", "dosettes?")),
    ("ready_to_drink", re.compile(r"(?<![a-z])cold brew(?![a-z])")),
    ("drip_bags", _rx("drip ?bags?", "steeped", "coffee bags", "sachets?", "pour[- ]over bags?", "single serve",
                      "drip coffee box(?:es)?")),
    ("instant", _rx("instant", "instantanee?s?", "soluble", "concentrates?", "cold brew (?:can|bottle|concentrate)s?",
                    "ready to drink", "rtd", "cans?", "bottles?", "canettes?")),
    ("tea", _rx("tea", "teas", "the (?:noir|vert|blanc|oolong|chai|earl grey)", "chai", "matcha", "tisanes?",
                "rooibos", "earl grey", "oolong")),
    ("syrup_food", _rx("syrups?", "sirops?", "sauces?", "chocolates?", "chocolat", "hot chocolate",
                       "cocoa", "cacao", "cookies?", "biscuits?", "granola", "candy", "milk", "lait", "oat ?milk", "creamer", "sugar", "sucre", "cascara")),
    ("bundle", _rx("bundles?", "samplers?", "starter packs?", "try these", "tasting packs?", "favou?rites packs?", "gift baskets?", "paniers?",
                   "ensembles?", "decouvertes?", "sample packs?", "variety packs?", "gift (?:box|set|pack|idea)s?",
                   "coffrets?", "boites? cadeaux?", "advent", "tasting (?:box|set|flight|kit)",
                   "trio", "duo", "discovery (?:box|pack)", "tasting flight")),
    ("cleaning", _rx("cleaning", "cleaner", "cafiza", "urnex", "descal(?:er|ing)", "detartrant", "rinza",
                     "dezcal", "grindz", "puly", "tablets?")),
    ("equipment", _rx(
        "grinders?", "moulins?", "kettles?", "bouilloires?", "drippers?", "brewers?", "filters? papers?", "filters",
        "paper filters?", "filtres?(?: papier)?", "scales?", "balances?", "french press(?:es)?", "aeropress",
        "chemex", "v60", "hario", "fellow", "bodum", "baratza", "comandante", "1zpresso", "timemore",
        "espresso machines?", "machines?", "tampers?", "portafilters?", "carafes?", "servers?", "pitchers?",
        "milk jugs?", "jugs?", "third wave water", "water filters?", "brewing water", "coffee makers?",
        "moccamaster", "technivorm", "breville", "la marzocco", "mahlkonig", "mahlkoenig", "rocket espresso",
        "equipment", "equipements?", "gear", "accessor(?:y|ies)", "accessoires?", "brewing", "moka pots?",
        "cafetieres?", "percolators?", "canisters?", "airscape", "clips?", "spoons?", "cuilleres?", "knock box",
        "brushes?", "brosses?", "replacement", "burrs?", "gaskets?", "parts?", "pieces", "baskets?",
        "refractometers?", "thermometers?", "trays?")),
    ("drinkware", _rx("mugs?", "tasses?", "cups?", "tumblers?", "glass(?:es)?", "verres?", "thermos",
                      "bottles?", "drinkware", "keepcup", "travel mug", "ceramics?")),
    ("merch", _rx("merch(?:andise)?", "t-?shirts?", "shirts?", "tees?", "hoodies?", "sweatshirts?", "crewnecks?",
                  "hats?", "caps?", "tuques?", "beanies?", "toques?", "totes?", "tote bags?", "stickers?",
                  "autocollants?", "aprons?", "tabliers?", "socks?", "posters?", "prints?", "books?",
                  "livres? de", "candles?", "chandelles?", "pins?", "keychains?", "ornaments?", "patch(?:es)?",
                  "bandanas?", "puzzles?", "cards?", "magnets?", "postcards?", "apparel", "vetements?", "coasters?",
                  "journals?", "notebooks?", "sacks?", "burlap", "jute")),
    ("service", _rx("workshops?", "ateliers?", "class(?:es)?", "cours", "courses?", "lessons?", "training",
                    "formations?", "tickets?", "events?", "carbon offset", "donations?", "dons?", "tips?",
                    "shipping", "livraison", "insurance", "deposit", "rental", "location", "repair", "catering",
                    "traiteur", "test product", "talks?", "tours?", "guided")),
    ("wholesale", _rx("wholesale", "b2b", "grossiste", "cafe ?service", "office coffee")),
]

# Words that also appear in genuine coffee names ("Espresso Bar Blend", "Swiss Water Decaf", "Filter
# Roast", "Chocolate Bomb"), so they only exclude when the roaster hasn't typed the product as coffee.
SOFT_CATEGORIES = {"syrup_food", "merch", "equipment"}
LIQUID_RX = re.compile(r"\d\s*(?:ml|l|litres?|liters?|cl)(?![a-z])|bouteilles?|bottles?|cans?(?![a-z])|canettes?")
# "4-Pack", "12 Pack": cold brew sold by the pack is cans/bottles, not beans.
PACK_COUNT_RX = re.compile(r"(?<![a-z0-9])\d+\s*[- x]?\s*packs?(?![a-z])")

# Words no coffee name uses, so they exclude even when the product is typed or sized like coffee
# ("Autumn Leaves 9oz VH Candle" tagged coffee, "Tablette de chocolat Pérou 72%", "Coffee Rub").
HARD_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("seasoning", _rx("seasoning(?: coffee| beans?)?", "grinder seasoning")),  # beans for breaking in grinders
    ("syrup_food", _rx("hot chocolate", "chocolat chaud", "tablettes? de chocolat", "chocolate bars?", "pop ?corn",
                       "(?:coffee|bbq|steak|spice) rubs?", "barbecue", "bbq")),
    ("merch", _rx("candles?", "bougies?", "soaps?", "savons?", "lip balms?", "baumes? a levres")),
    ("equipment", _rx("airscape", "canisters?", "knock ?(?:box|cube|drawer)s?", "funnels?", "replacements?", "wdt",
                      "egalisateurs?", "cognage", "bacs? a marc", "reservoirs?", "pressage", "tapis",
                      "tools?", "outils?")),
    ("drinkware", _rx("huskee ?cups?")),
    ("cleaning", _rx("clean powder", "brew clean", "cafetto")),
    ("service", _rx("masterclass(?:es)?")),
]
# Product types that are never beans even though they may contain "cafe"/"coffee" ("Cafe Supplies").
NON_COFFEE_TYPE_RX = _rx("supplies", "fournitures", "tools?", "outils?", "marchandise", "thes?")
TEA_TYPE_RX = _rx("thes?")
# Only as a product type: titles name blends after bakeries ("Kinden's Bakery and Café Blend").
BAKERY_TYPE_RX = _rx("bakehouse", "bakery", "boulangerie", "patisserie")
# Virgin Hill files its shop goods (glasses, toffee, meringues, candles) under "Boutique"; coffee is "Coffee".
SHOP_TYPE_RX = _rx("boutique")
# Options like "$25.00 / $50.00": a gift card dressed up as a product ("A Gift of Coffee").
MONEY_OPTION_RX = re.compile(r"\$\s*\d+(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?\s*\$")

# Strong evidence the product is coffee beans.
COFFEE_TYPE_RX = _rx(
    "coffee", "coffees", "cafe", "cafes", "espresso", "espressos", "blend", "blends", "melanges?",
    "single origins?", "origine unique", "beans?", "whole bean", "grains?", "roast", "roasts", "torrefaction",
    "decaf", "decafeine", "filter", "filtre", "sac de cafe", "seasonal", "micro ?lots?", "omni",
)
# Words that only make sense on a coffee: varietals, farm terms, processing.
COFFEE_NAME_RX = _rx(
    "gesha", "geisha", "sidra", "caturra", "catuai", "typica", "pacamara", "maragogype", "sl-?28",
    "sl-?34", "heirloom", "(?:pink|red|yellow|striped) bourbon", "bourbon pointu", "castillo", "wush ?wush", "pink bourbon", "java", "mokka", "laurina", "eugenioides",
    "finca", "hacienda", "fazenda", "estate", "cooperative", "cooperativa", "washing station", "station",
    "peaberry", "supremo", "excelso", "aa", "ab", "lot", "micro ?lot", "anaerobic", "washed", "natural",
    "honey process", "decaf", "decaffeinated", "espresso", "roast", "blend",
)
GRIND_OPTION_RX = _rx(
    "whole ?bean", "en grains?", "grains? entiers?", "ground", "moulu", "grind", "mouture", "espresso",
    "french press", "filter", "filtre", "drip", "pour ?over", "piston", "chemex", "aeropress", "moka",
    "cone", "percolator",
)

ORIGINS: dict[str, str] = {
    "ethiopia": "Ethiopia", "ethiopie": "Ethiopia", "ethiopian": "Ethiopia", "yirgacheffe": "Ethiopia",
    "sidamo": "Ethiopia", "guji": "Ethiopia",
    "kenya": "Kenya", "colombia": "Colombia", "colombie": "Colombia", "colombian": "Colombia",
    "brazil": "Brazil", "bresil": "Brazil", "brasil": "Brazil", "brazilian": "Brazil",
    "guatemala": "Guatemala", "honduras": "Honduras", "costa rica": "Costa Rica",
    "el salvador": "El Salvador", "salvador": "El Salvador", "nicaragua": "Nicaragua", "panama": "Panama",
    "peru": "Peru", "perou": "Peru", "bolivia": "Bolivia", "bolivie": "Bolivia", "ecuador": "Ecuador",
    "equateur": "Ecuador", "mexico": "Mexico", "mexique": "Mexico", "chiapas": "Mexico", "oaxaca": "Mexico",
    "rwanda": "Rwanda", "burundi": "Burundi", "uganda": "Uganda", "ouganda": "Uganda",
    "tanzania": "Tanzania", "tanzanie": "Tanzania", "congo": "DR Congo", "drc": "DR Congo",
    "yemen": "Yemen", "india": "India", "inde": "India", "indonesia": "Indonesia", "indonesie": "Indonesia",
    "sumatra": "Indonesia", "java": "Indonesia", "sulawesi": "Indonesia", "bali": "Indonesia",
    "flores": "Indonesia", "papua new guinea": "Papua New Guinea", "png": "Papua New Guinea",
    "papouasie": "Papua New Guinea", "timor": "Timor-Leste", "vietnam": "Vietnam", "yunnan": "China",
    "china": "China", "chine": "China", "myanmar": "Myanmar", "thailand": "Thailand", "laos": "Laos",
    "hawaii": "Hawaii", "kona": "Hawaii", "jamaica": "Jamaica", "jamaique": "Jamaica",
    "blue mountain": "Jamaica", "dominican": "Dominican Republic", "haiti": "Haiti", "cuba": "Cuba",
    "malawi": "Malawi", "zambia": "Zambia", "zimbabwe": "Zimbabwe", "philippines": "Philippines",
    "taiwan": "Taiwan", "nepal": "Nepal", "cameroon": "Cameroon", "cameroun": "Cameroon",
}
_ORIGIN_RX = _rx(*sorted(ORIGINS, key=len, reverse=True))

PROCESSES: list[tuple[str, re.Pattern[str]]] = [
    ("Anaerobic", _rx("anaerobic", "anaerobie", "anaerobique")),
    ("Carbonic", _rx("carbonic maceration", "carbonic", "maceration carbonique")),
    ("Co-ferment / infused", _rx("co-?ferment(?:ed|ation)?", "infused", "infuse", "thermal shock")),
    ("Honey", _rx("honey(?: process(?:ed)?)?", "miel", "pulped natural", "black honey", "red honey",
                  "yellow honey")),
    ("Natural", _rx("natural", "naturals", "nature", "naturel", "dry process(?:ed)?", "sun[- ]dried")),
    ("Washed", _rx("washed", "lave", "fully washed", "wet process(?:ed)?")),
    ("Wet-hulled", _rx("wet[- ]hulled", "giling basah")),
]

_ROAST_RX = [
    ("Medium-dark", re.compile(r"medium[\s_-]*dark|mi[\s-]*fonce")),
    ("Medium-light", re.compile(r"medium[\s_-]*light|mi[\s-]*(?:clair|pale)")),
    ("Light", re.compile(r"(?<![a-z])(?:light|pale|claire?|blonde?)(?![a-z])")),
    ("Medium", re.compile(r"(?<![a-z])(?:medium|moyenne?|medi?um)(?![a-z])")),
    ("Dark", re.compile(r"(?<![a-z])(?:dark|foncee?|french roast|italian roast)(?![a-z])")),
]
# Only trust a roast word when it is attached to "roast"/"torréfaction" or sits in a roast tag;
# otherwise "dark chocolate" tasting notes would mark everything dark.
_ROAST_CONTEXT = re.compile(
    r"(?:roast|torrefaction|torref|profile|degree)[\s_:-]*(?:level|profile)?[\s_:-]*"
    r"([a-z][a-z\s_-]{2,15})"
    r"|([a-z][a-z\s_-]{2,15}?)[\s_-]*(?:roast|blend|torrefaction|torrefie)"
)

DECAF_RX = _rx("decaf", "decafs", "decafeine", "decaffeinated", "decaffeine", "swiss water", "sans cafeine",
               "mountain water", "e\\.?a\\.? decaf", "sugar ?cane decaf")
HALF_CAF_RX = _rx("half ?caf", "demi-?cafeine", "half decaf")
BLEND_RX = _rx("blend", "blends", "melange", "assemblage", "house")
ESPRESSO_RX = _rx("espresso", "espressos")
FILTER_RX = _rx("filter", "filtre", "pour ?over", "drip")
SAMPLE_RX = _rx("samples?", "echantillons?", "tasters?", "mini")


@dataclass
class Classification:
    category: str  # coffee | <exclude category> | unknown
    reason: str
    origins: list[str] = field(default_factory=list)
    process: list[str] = field(default_factory=list)
    roast: str | None = None
    decaf: bool = False
    half_caf: bool = False
    blend: bool = False
    style: str | None = None  # espresso | filter | omni


def _first_match(rx: re.Pattern[str], *texts: str) -> str | None:
    for t in texts:
        if m := rx.search(t):
            return m.group(0)
    return None


def detect_roast(*texts: str) -> str | None:
    for text in texts:
        for m in _ROAST_CONTEXT.finditer(text):
            fragment = m.group(1) or m.group(2) or ""
            for name, rx in _ROAST_RX:
                if rx.search(fragment):
                    return name
    return None


def classify(
    title: str,
    product_type: str = "",
    tags: list[str] | None = None,
    option_names: list[str] | None = None,
    option_values: list[str] | None = None,
    has_weight: bool = False,
) -> Classification:
    t_title = fold(title)
    t_type = fold(product_type or "")
    t_tags = fold(" | ".join(tags or []))
    t_tags_spaced = t_tags.replace("_", " ")
    t_opts = fold(" | ".join((option_names or []) + (option_values or [])))

    # Exclusion categories win when they appear in the title or product type. The coffee words in
    # a title like "Coffee Mug" or "Café Subscription" don't rescue it.
    type_is_coffee = bool(COFFEE_TYPE_RX.search(t_type)) and not NON_COFFEE_TYPE_RX.search(t_type)
    green_hit: str | None = None  # green beans are coffee for home roasters: keep looking, then extract attributes
    for category, rx in HARD_RULES:
        if hit := _first_match(rx, t_title, t_type):
            return Classification(category=category, reason=f"'{hit}' in title/type")
    if TEA_TYPE_RX.search(t_type):
        return Classification(category="tea", reason=f"tea product type '{t_type}'")
    if BAKERY_TYPE_RX.search(t_type):
        return Classification(category="syrup_food", reason=f"bakery product type '{t_type}'")
    if SHOP_TYPE_RX.search(t_type):
        return Classification(category="merch", reason=f"shop product type '{t_type}'")
    values = [fold(v).strip() for v in option_values or [] if v.strip()]
    if values and all(MONEY_OPTION_RX.fullmatch(v) for v in values):
        return Classification(category="gift_card", reason="options are dollar amounts")
    for category, rx in EXCLUDE_RULES:
        hit = _first_match(rx, t_title, t_type)
        if hit is None:
            continue
        hit_only_in_title = rx.search(t_type) is None
        if category in SOFT_CATEGORIES and hit_only_in_title:
            # e.g. "Chocolate Bomb Espresso" typed as Coffee, "Swiss Water Decaf" in 340g bags,
            # "Apricot Cookie - Peru Yellow Caturra" (named after its tasting notes).
            title_is_coffee = bool(_ORIGIN_RX.search(t_title) or COFFEE_NAME_RX.search(t_title))
            if category == "syrup_food":
                if type_is_coffee or (title_is_coffee and not re.search(r"covered|enrobe", t_title)):
                    continue
            elif has_weight:
                continue  # sold in labelled bag sizes, e.g. "Espresso Bar Blend 340g"
        if category == "ready_to_drink" and not (LIQUID_RX.search(t_title + " | " + t_opts) or PACK_COUNT_RX.search(t_opts)):
            continue  # "Cold Brew Blend" sold as beans
        if category == "instant" and hit in {"can", "cans", "bottle", "bottles"} and (type_is_coffee or has_weight):
            continue
        if category == "drinkware" and hit in {"cup", "cups"} and re.search(r"cup of excellence|cupping", t_title):
            continue
        if category == "wholesale" and has_weight:
            break  # Bulk beans are still beans.
        if category == "green_coffee":
            green_hit = hit
            continue  # "Green Coffee Sampler Bundle" is still a bundle
        return Classification(category=category, reason=f"'{hit}' in title/type")

    evidence = []
    if COFFEE_TYPE_RX.search(t_type):
        evidence.append("type")
    if COFFEE_TYPE_RX.search(t_tags_spaced) or "origin" in t_tags or "roast" in t_tags:
        evidence.append("tags")
    if GRIND_OPTION_RX.search(t_opts):
        evidence.append("grind options")
    if _ORIGIN_RX.search(t_title) or COFFEE_TYPE_RX.search(t_title) or COFFEE_NAME_RX.search(t_title):
        evidence.append("title")

    if green_hit and not evidence:
        return Classification(category="green_coffee", reason=f"'{green_hit}' in title/type")
    # Weight alone isn't enough (a bag of chocolate has a weight), but weight + any coffee signal is.
    if not evidence:
        return Classification(category="unknown", reason="no coffee signals")
    if not has_weight and evidence == ["tags"]:
        return Classification(category="unknown", reason="only tag evidence and no size")

    attr_text = [t_title, t_type, t_tags_spaced]
    origins = sorted({ORIGINS[m.group(0)] for t in attr_text for m in _ORIGIN_RX.finditer(t)})
    process = [name for name, rx in PROCESSES if any(rx.search(t) for t in attr_text)]
    # "natural" alone in tags is often a marketing word; require it in title or a process tag.
    if "Natural" in process and not (
        PROCESSES[4][1].search(t_title) or re.search(r"process[^|]*natur", t_tags_spaced)
    ):
        process.remove("Natural")
    decaf = bool(_first_match(DECAF_RX, t_title, t_type, t_tags_spaced))
    half_caf = bool(_first_match(HALF_CAF_RX, t_title, t_type))
    blend = bool(_first_match(BLEND_RX, t_title, t_type)) or len(origins) > 1
    is_esp = bool(_first_match(ESPRESSO_RX, t_title, t_type, t_tags_spaced))
    is_fil = bool(_first_match(FILTER_RX, t_title, t_type, t_tags_spaced))
    style = "omni" if (is_esp and is_fil) or "omni" in t_title + t_tags else "espresso" if is_esp else "filter" if is_fil else None

    return Classification(
        category="green_coffee" if green_hit else "coffee",
        reason=f"'{green_hit}' in title/type" if green_hit else "+".join(evidence),
        origins=origins,
        process=process,
        roast=detect_roast(t_tags_spaced, t_title, t_type),
        decaf=decaf and not half_caf,
        half_caf=half_caf,
        blend=blend,
        style=style,
    )


# Beans meant for cafes, restaurants and offices: often listed publicly (and cheap per kg) but not
# really a retail offer. They stay "coffee"; this only flags them.
WHOLESALE_RX = _rx("wholesale", "b2b", "grossistes?", "white ?label", "whitelabel", "private label",
                   "food ?service", "horeca", "office coffee", "cafe ?service",
                   "display shippers?")  # retail shelf stock (e.g. 48 bags) sold to shops
# Too generic for titles ("Restaurant Blend" is a retail name too), fine as a product type.
WHOLESALE_TYPE_RX = _rx("restaurants?")
# Title suffix conventions: "Polaris Espresso - W" (Equator), "Dark Roast Blend (WS 5lb)" (Birdy).
WHOLESALE_TITLE_RX = re.compile(r"\s[-–—]\s*ws?\s*$|\(\s*ws?(?:\)|\s)")
# Tags are noisier: wholesale-portal apps tag retail products too ("wholesale-app-category-..."), a bare
# "wholesale" tag often means "also sold wholesale", and "no-wholesale" means the opposite. Only tags
# that say the product is *for* wholesale count.
WHOLESALE_TAG_RX = re.compile(
    r"^(?:wholesale[- ]?only|standard wholesale|wholesale[_:].+|white ?label|whitelabel|private ?label"
    r"|b2b(?:[- ].*)?|grossiste[- ]?seulement)$"
)


def is_wholesale(title: str, product_type: str = "", tags: list[str] | None = None) -> str | None:
    """Why a listing looks like wholesale/B2B rather than retail, or None."""
    t_title, t_type = fold(title), fold(product_type or "")
    if m := _first_match(WHOLESALE_RX, t_title, t_type):
        return m
    if m := _first_match(WHOLESALE_TYPE_RX, t_type):
        return m
    if WHOLESALE_TITLE_RX.search(t_title):
        return "title marker"
    for tag in tags or []:
        t = fold(tag).strip()
        if WHOLESALE_TAG_RX.match(t):
            return f"tag '{t}'"
    return None


# A variant option selling the beans unroasted ("Whole Beans / Green Beans / 1 Lb"), unless the option says
# it gets roasted ("600g green beans / Roasted black": sold by green weight, then roasted for you).
GREEN_VARIANT_RX = _rx("green beans?", "green coffee", "unroasted", "cafe vert", "grains? verts?", "non torrefies?")
ROASTED_RX = _rx("roasted", "torrefies?")


def is_green_variant(variant_title: str) -> bool:
    t = fold(variant_title or "")
    return bool(GREEN_VARIANT_RX.search(t)) and not ROASTED_RX.search(t)


# Formats offered as options of an otherwise whole-bean product ("Original / Soft Pods", "1 lb / Keurig / K-Cup",
# "42 x 2.5 oz Portion Packs"). "Espresso Pod Grind" is a grind setting, not pods.
POD_VARIANT_RX = re.compile(r"(?<![a-z])(?:soft )?pods?(?![a-z])(?! grind)|(?<![a-z])(?:k-?cups?|keurig|capsules?|"
                            r"nespresso|dosettes?)(?![a-z])")
PORTION_VARIANT_RX = _rx("portion packs?", "fraction packs?", "frac packs?")


def variant_category(variant_title: str) -> str | None:
    """The category a single variant falls into when its option says it isn't whole roasted beans, else None."""
    t = fold(variant_title or "")
    if is_green_variant(variant_title):
        return "green_coffee"
    if PORTION_VARIANT_RX.search(t):
        return "portion_packs"
    if POD_VARIANT_RX.search(t):
        return "pods"
    return None


def is_sample(variant_title: str, grams: float | None) -> bool:
    return bool(SAMPLE_RX.search(fold(variant_title or ""))) or (grams is not None and grams < 150)
