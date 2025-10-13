from custom_exceptions import FailedSectionLength, FailedSectionHeight, FailedHeightLimit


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

    def set_color(self) -> tuple[int, int , int]:
        if self.emb_type == "plastic pallet":
            return 45, 94, 214
        elif self.emb_type == "paper pallet":
            return 197, 39, 245
        else:
            return 217, 168, 43

class Racking:
    def __init__(self, x, y, rgb, factory):
        self.sections = []
        self.current_section: Section | None = None
        self.articlesNbr_assigned = set()
        self.emb_assigned = set()
        self.rgb: tuple[int, int, int] = rgb

        self.rack_length = 3700
        self.rack_width = 1200

        self.height_limits_per_factory = {'VS': 5740, 'VV': 10000, 'Common': 10000}
        self.height_limit = self.assign_height_limit(factory)

        self.section_inner_length = 3600
        self.current_height = 0
        self.space_above_emb = 150
        self.space_inbetween_emb = 40
        self.beam_height = 140

        self.x = x
        self.y = y
        self.section_y = self.y

    def assign_height_limit(self, factory: str) -> bool:
        return self.height_limits_per_factory[factory]

    def try_to_add_article_to_racking(self, article, create_new_section) -> str:
        try:
            self.add_article_to_racking(article, create_new_section)
            return "success"

        except FailedSectionLength:
            return "failed_section_length"
        except FailedSectionHeight:
            return "failed_section_height"
        except FailedHeightLimit:
            return "failed_height_limit"

    def add_article_to_racking(self, article, create_new_section) -> None:
        height_to_add = article.emb_height + self.space_above_emb

        if not self.sections or create_new_section:
            beam_height = 0 if self.current_height == 0 else self.beam_height
            self.create_new_section(height_to_add + beam_height)
            self.current_height += height_to_add + beam_height
            self.section_y += height_to_add + beam_height

        self.current_section.add_article_to_section(article)
        self.articlesNbr_assigned.add(article.article_num)
        self.emb_assigned.add(article.emb_name)

    def create_new_section(self, height) -> None:
        if self.current_height == 0:
            beam_height = 0
        else:
            beam_height = 140

        if self.current_height + height + beam_height > self.height_limit:
            raise FailedHeightLimit

        self.current_section = Section(length=self.section_inner_length, height=height, beam=beam_height,
                                       x=self.x, y=self.section_y, space_above_emb=self.space_above_emb,
                                       space_inbetween_emb=self.space_inbetween_emb, height_limit=self.height_limit)
        self.sections.append(self.current_section)


class Section:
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

        self.section_x = x + 100 + self.space_inbetween_emb # Är bredden på sidobalken + mellanrummet i sidleds
        self.section_y = y
        self.emb_x = self.section_x
        self.emb_y = y + beam


    def add_article_to_section(self, article) -> None:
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

