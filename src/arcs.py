"""Major arcs, shared by the Streamlit app and the static site."""

# Major arcs, following the Dragon Ball Wiki "List of Sagas" groups. The Trunks Saga sits in the wiki's
# Frieza-Androids Interlude; it folds into the Androids arc here so DBZ reads as four major arcs.
# Our Red Ribbon Army Saga already covers the wiki's General Blue and Commander Red sagas.
ARC_GROUPS: list[tuple[str, str, list[str]]] = [
    ("Son Goku's Boyhood", "Dragon Ball", ["Emperor Pilaf Saga", "Tournament Saga"]),
    ("Red Ribbon Army", "Dragon Ball", ["Red Ribbon Army Saga", "Fortuneteller Baba Saga"]),
    ("Piccolo", "Dragon Ball", ["Tien Shinhan Saga", "King Piccolo Saga", "Piccolo Jr. Saga"]),
    ("Saiyan", "Dragon Ball Z", ["Raditz Saga", "Vegeta Saga"]),
    ("Frieza", "Dragon Ball Z", ["Namek Saga", "Captain Ginyu Saga", "Frieza Saga"]),
    ("Androids", "Dragon Ball Z", ["Trunks Saga", "Androids Saga", "Imperfect Cell Saga", "Perfect Cell Saga", "Cell Games Saga"]),
    ("Majin Buu", "Dragon Ball Z", ["Great Saiyaman Saga", "World Tournament Saga", "Babidi Saga", "Majin Buu Saga", "Fusion Saga", "Kid Buu Saga"]),
]
SAGA_TO_ARC = {saga: arc for arc, _, sagas in ARC_GROUPS for saga in sagas}
ARC_SAGAS = {arc: sagas for arc, _, sagas in ARC_GROUPS}
