PLACES = {
    "Orchards": "Huertos",
    "Woodlands": "Bosques",
    "Quarry": "Cantera",
    "Market": "Mercado",
    "Commons": "Plaza",
    "Harbor": "Puerto",
}
PHASES = {
    "Morning": "Mañana",
    "Afternoon": "Tarde",
    "Evening": "Atardecer",
    "Night": "Noche",
}
SEASONS = {
    "Spring": "Primavera",
    "Summer": "Verano",
    "Autumn": "Otoño",
    "Winter": "Invierno",
}
WEATHER = {
    "Clear": "Despejado",
    "Cloudy": "Nublado",
    "Windy": "Ventoso",
    "Rain": "Lluvia",
    "Storm": "Tormenta",
    "Snow": "Nieve",
}
POLICIES = {
    "Equal shares": "Reparto equitativo",
    "Common table": "Mesa común",
    "Private stores": "Reservas privadas",
}
PROJECTS = {
    "Irrigation": "Riego",
    "Breakwater": "Rompeolas",
    "Tree nursery": "Vivero",
    "Stoneworks": "Cantería",
    "Granary": "Granero",
    "Bathhouse": "Casa de baños",
}
ROLES = {
    "Grower": "Agricultor",
    "Beekeeper": "Apicultor",
    "Fisher": "Pescador",
    "Sailor": "Marinero",
    "Forester": "Silvicultor",
    "Carpenter": "Carpintero",
    "Miner": "Minero",
    "Mason": "Albañil",
    "Merchant": "Comerciante",
    "Weaver": "Tejedor",
    "Healer": "Sanador",
    "Teacher": "Maestro",
    "Child": "Menor",
}
BIOMES = {
    "River": "Río",
    "Plains": "Llanuras",
    "Forest": "Bosque",
    "Mountains": "Montañas",
    "Volcano": "Volcán",
    "Snow": "Nieve",
    "Coast": "Costa",
    "Orbit": "Órbita",
}
RESOURCES = {
    "food": "comida",
    "wood": "madera",
    "stone": "piedra",
    "metal": "metal",
    "power": "electricidad",
    "parts": "piezas",
    "energy": "energía",
    "pads": "secciones de nave",
}
CONDITIONS = {
    "Healthy": "Saludable",
    "Hungry": "Hambriento",
    "Malnourished": "Desnutrido",
    "Ill": "Enfermo",
    "Critical": "Crítico",
    "Deceased": "Fallecido",
}
CAUSES = {
    "starvation": "inanición",
    "old age": "vejez",
}
TOOLS = {
    "Stone kit": "Juego de piedra",
    "Bronze kit": "Juego de bronce",
    "Steel kit": "Juego de acero",
    "Power kit": "Juego eléctrico",
}
LANDS = {
    "Orbit": "Órbita",
}
ALL = {}
for _group in (
    PLACES, PHASES, SEASONS, WEATHER, POLICIES, PROJECTS,
    ROLES, BIOMES, RESOURCES, CONDITIONS, CAUSES, TOOLS, LANDS,
):
    ALL.update(_group)


def label(key):
    return ALL.get(key, key)


def place_label(world, key):
    custom = (world or {}).get("names", {}).get("labels", {}).get(key)
    if custom and custom != key:
        return custom
    return label(key)
