from custom_exceptions import FailedSectionLength, FailedSectionHeight, FailedHeightLimit, FailedBiggerThanL4OnShelf

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cost_manager import RacksCost


class Emb:
    def __init__(self, x, y, length, height, article_num, emb_name, emb_type):
        self.x = x
        self.y = y
        self.length = length
        self.height = height
        self.article_num = article_num
        self.name = emb_name
        self.emb_type = emb_type
        self.emb_color = self.set_color()

    def set_color(self) -> tuple[int, int, int]:
        if self.emb_type == "plastic pallet":
            return 45, 94, 214
        elif self.emb_type == "paper pallet":
            return 197, 39, 245
        else:
            return 217, 168, 43


class Section:
    def __init__(self, x, y, rgb, factory, racks_cost, article_type: str, type_of_beam):
        self.racks_cost: RacksCost = racks_cost
        self.sections = []
        self.current_shelf: Shelf | None = None
        self.articlesNbr_assigned = set()
        self.emb_assigned = set()
        self.rgb: tuple[int, int, int] = rgb
        self.article_type = article_type

        self.type_of_beam = type_of_beam
        self.beam_height = None

        self.rack_length = None
        self.rack_width = None
        self.shelf_inner_length = None

        self.height_limits_per_factory = {'VS': 7000, 'VV': 10000, 'Common': 10000}
        self.height_limit = self.assign_height_limit(factory)
        self.shelf_heights = {'L1-L3': 766, 'L4': 966}
        self.current_height = 0
        self.space_above_emb = 150
        self.space_inbetween_emb = 60

        self.x = x
        self.y = y
        self.section_y = self.y

        self.weight = 0
        self.on_floor_shelf = True

        self.set_section_properties()

    def set_section_properties(self) -> None:
        if self.type_of_beam == "beam_3600":
            self.beam_height = 140
            self.shelf_inner_length = 3600
        elif self.type_of_beam == "beam_1900":
            self.beam_height = 100
            self.shelf_inner_length = 1900

        self.rack_length = self.shelf_inner_length + 90
        self.rack_width = 1470 if self.article_type == "g_emb" else 1200

    def decide_height_for_shelf(self, height) -> int:
        if height <= 766:
            new_height = self.shelf_heights['L1-L3']
        elif height <= 966:
            new_height = self.shelf_heights['L4']
        else:
            new_height = height

        return new_height + self.space_above_emb

    def assign_height_limit(self, factory: str) -> bool:
        return self.height_limits_per_factory[factory]

    def try_to_add_article_to_section(self, article, create_new_section) -> str:
        try:
            self.add_article_to_section(article, create_new_section)
            return "success"

        except FailedSectionLength:
            return "failed_section_length"
        except FailedSectionHeight:
            return "failed_section_height"
        except FailedHeightLimit:
            return "failed_height_limit"
        except FailedBiggerThanL4OnShelf:
            return "failed_bigger_than_l4_on_shelf"

    def add_article_to_section(self, article, create_new_section) -> None:
        if create_new_section and len(self.sections) > 0:
            self.on_floor_shelf = False
        if article.emb_height > self.shelf_heights['L4']:
            if not self.on_floor_shelf:
                raise FailedBiggerThanL4OnShelf

        if not self.sections or create_new_section:
            height_to_add = self.decide_height_for_shelf(article.emb_height)

            beam_height = 0 if self.current_height == 0 else self.beam_height
            self.create_new_shelf(height_to_add + beam_height)
            self.current_height += height_to_add + beam_height
            self.section_y += height_to_add + beam_height

        self.current_shelf.add_article_to_shelf(article)
        self.articlesNbr_assigned.add(article.article_num)
        self.emb_assigned.add(article.emb_name)

        if len(self.sections) > 1:
            self.weight += article.brutto_weight

    def create_new_shelf(self, height) -> None:
        if self.current_height == 0:
            beam_height = 0
        else:
            beam_height = self.beam_height

        if self.current_height + height + beam_height > self.height_limit:
            raise FailedHeightLimit

        self.current_shelf = Shelf(length=self.shelf_inner_length, height=height, beam=beam_height,
                                   x=self.x, y=self.section_y, space_above_emb=self.space_above_emb,
                                   space_inbetween_emb=self.space_inbetween_emb, height_limit=self.height_limit)
        self.sections.append(self.current_shelf)
        self.racks_cost.add_a_shelf_level(back_cover=False, type_of_beam=self.type_of_beam,
                                          beam_length=self.shelf_inner_length)


class Shelf:
    def __init__(self, length, height, beam, x, y, space_above_emb, space_inbetween_emb, height_limit):
        self.articlesNbr_assigned = set()
        self.emb_assigned = []
        self.space_above_emb = space_above_emb
        self.space_inbetween_emb = space_inbetween_emb
        self.length = length
        self.length_left = length - space_inbetween_emb
        self.height = height + beam
        self.height_limit = height_limit
        self.beam = beam

        self.section_x = x + 100 + self.space_inbetween_emb  # Är bredden på sidobalken + mellanrummet i sidleds
        self.section_y = y
        self.emb_x = self.section_x
        self.emb_y = y + beam

    def add_article_to_shelf(self, article) -> None:
        article_number = article.article_num
        emb = article.emb_name
        emb_width = article.emb_width
        emb_height = article.emb_height
        emb_type = article.emb_type

        self.emb_can_fit(emb_width, emb_height)  # Raises a custom error if it fails

        length_to_add = emb_width + self.space_inbetween_emb
        self.length_left -= length_to_add
        self.articlesNbr_assigned.add(article_number)
        self.emb_assigned.append(Emb(self.emb_x, self.emb_y, emb_width, emb_height, article_number, emb, emb_type))
        self.emb_x += length_to_add

    def emb_can_fit(self, emb_length: int, emb_height: int) -> None:
        if emb_height + self.space_above_emb + self.beam > self.height_limit:
            raise FailedHeightLimit

        elif emb_length + self.space_inbetween_emb > self.length_left:
            raise FailedSectionLength

        elif emb_height + self.space_above_emb + self.beam > self.height:
            raise FailedSectionHeight
