import pandas as pd

from rack_parts import import_parts_info

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rack_parts import Part


class RacksCost:
    def __init__(self):
        # self.parts = {
        #     "beam_3600": {"count": 0, "unit_cost": 868},
        #     "beam_1900": {"count": 0, "unit_cost": 402},
        #     "beam_lock": {"count": 0, "unit_cost": 3},
        #     "medium_frame_6m": {"count": 0, "unit_cost": 2323},
        #     "heavy_frame_6m": {"count": 0, "unit_cost": 2629},
        #     "medium_frame_5m": {"count": 0, "unit_cost": 2018},
        #     "heavy_frame_5m": {"count": 0, "unit_cost": 2251},
        #     "decking": {"count": 0, "unit_cost": 621},  # mellanlägg
        #     "frame_protection": {"count": 0, "unit_cost": 1715},
        #     "pillar_protection": {"count": 0, "unit_cost": 377},
        #     "back_cover_1": {"count": 0, "unit_cost": 0},
        #     "back_cover_2": {"count": 0, "unit_cost": 0},
        #     "back_cover_add_on": {"count": 0, "unit_cost": 68},
        #     "joint_sleeve": {"count": 0, "unit_cost": 274},  # skarvhylsa
        #     "work_time": {"count": 0, "unit_cost": 2500},  # per section
        # }
        self.parts: dict[str, Part] = import_parts_info()  # kodnamnet för artikeln är nyckeln

    def add_a_shelf_level(self, back_cover: bool, type_of_beam: str, beam_length) -> None:
        if beam_length == 1900:
            decking_reduction = -2
        elif beam_length == 3400:
            decking_reduction = -1
        else:
            decking_reduction = 0

        self.parts[type_of_beam].add_part()
        self.parts["beam_lock"].add_part()
        self.parts["decking"].add_part(modify=decking_reduction)

        if back_cover:
            self.parts["back_cover_add_on"].add_part()

    def add_a_new_section(self, back_cover: bool, type_of_frame: str, double_frames: bool) -> None:
        beams_to_add = 2 if double_frames else 0
        work_time_to_add = 1 if double_frames else 0

        self.parts[type_of_frame].add_part(modify=beams_to_add)
        self.parts["work_time"].add_part(modify=work_time_to_add)
        self.parts["pillar_protection"].add_part()

        if back_cover:
            self.parts["back_cover_1"].add_part()
            self.parts["back_cover_2"].add_part()
        if double_frames:
            self.parts["joint_sleeve"].add_part()

    def calculate_total_cost(self) -> float:
        """Calculates the total cost by summing all parts * their unit cost."""
        total = 0
        for part, data in self.parts.items():
            total += data.total_cost()
        return total

    def to_dict(self) -> dict[str, dict[str, float]]:
        """Return a summary dictionary with counts, costs, and totals for Excel export."""
        return {
            part.part_name: {
                "count": part.count,
                "unit_cost": part.price,
                "total_cost": part.count * part.price,
            }
            for part in self.parts.values()
            if part.count > 0
        }

    def export_to_excel(self, filename: str = "ställage kostnad.xlsx") -> None:
        # Convert dict → DataFrame
        df = pd.DataFrame(self.to_dict()).T.reset_index()
        df.rename(columns={
            "index": "Part",
            "count": "Antal",
            "unit_cost": "styck/pris",
            "total_cost": "Totalkostnad"
        }, inplace=True)

        # Add total row
        total = df["Totalkostnad"].sum()
        df.loc[len(df)] = ["TOTALT", "", "", total]

        # Export to Excel with formatting
        with pd.ExcelWriter(filename, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Kostnader")

            # Apply formatting
            ws = writer.sheets["Kostnader"]
            from openpyxl.styles import Font, Alignment, numbers

            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal="center")

            for row in ws.iter_rows(min_row=2, min_col=3, max_col=4):
                for cell in row:
                    cell.number_format = numbers.FORMAT_NUMBER_COMMA_SEPARATED1

            total_row = ws.max_row
            for cell in ws[total_row]:
                cell.font = Font(bold=True)
