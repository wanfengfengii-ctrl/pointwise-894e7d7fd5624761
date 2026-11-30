from dataclasses import dataclass

from drafts.catalog import Specimen
from drafts.grid import GridCell, GridFrame, validate_grid


@dataclass(frozen=True, slots=True)
class Revision:
    revision_id: str
    frame: GridFrame
    layer: str
    cells: tuple[GridCell, ...]
    specimens: tuple[Specimen, ...]


def save_revision(catalog, store, frame_id, layer, cells):
    frame = catalog.get_frame(frame_id)
    ordered = validate_grid(frame, layer, cells)
    referenced = sorted({cell.specimen_id for cell in ordered if cell.specimen_id is not None})
    specimens = tuple(catalog.get_specimen(specimen_id) for specimen_id in referenced)
    revision_id = store.insert(frame, layer, ordered, specimens)
    return Revision(revision_id, frame, layer, ordered, specimens)


def get_revision(store, revision_id):
    return Revision(revision_id, *store.get(revision_id))
