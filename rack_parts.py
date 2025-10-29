import pandas
import pandas as pd
from dataclasses import dataclass


@dataclass
class Part:
    code_name: str
    part_name: str
    price: float
    belongs_to: str  # Om delen skall räknas per sektion eller per hyllplan. "Sektion", "Hyllplan"
    quantity: int
    count: int = 0

    @property
    def total_cost(self) -> float:
        return self.price * self.count

    def add_part(self, modify=0):
        self.count += self.quantity + modify # kan också minska som t.ex vid mellanlägg.


def import_parts_info() -> dict:
    df = pd.read_excel("Stallage lista.xlsx", sheet_name="Sheet1")

    parts: dict[str, Part] = {}

    for _, row in df.iterrows():
        code_name = row['Kod namn']
        part_name = row['Benämning']
        unit_cost = float(row["Pris/ SEK"])
        belongs_to = str(row['Racks del'])
        quantity = int(row['Antal'])

        parts[code_name] = Part(code_name, part_name, unit_cost, belongs_to, quantity)


    return parts
