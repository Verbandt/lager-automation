from keras.src.utils.naming import reset_uids
from mypy.checkexpr import defaultdict

from custom_exceptions import FailedSectionLength, FailedSectionHeight, FailedHeightLimit


class Racking:
    def __init__(self, x, y):
        self.sections = {}
        self.current_section_key: int = 0
        self.current_section: Section | None = None
        self.articlesNbr_assigned = set()
        self.Emb_assigned = set()

        self.rack_length = 3600
        self.rack_width = 1200
        self.height_limit = 5500
        self.section_inner_length = 3400
        self.current_height = 0
        self.space_above_emb = 200
        self.space_inbetween_emb = 50

        self.x = x
        self.y = y

    def try_to_add_article_to_racking(self, article) -> str:
        try:
            self.add_article_to_racking(article)
            return "success"

        except FailedSectionLength:
            return "failed_section_length"
        except FailedSectionHeight:
            return "failed_section_height"
        except FailedHeightLimit:
            return "failed_height_limit"

    def add_article_to_racking(self, article) -> None:
        height_to_add = article.emb_height + self.space_above_emb

        if not self.sections:
            self.create_new_section(height_to_add)

        self.current_section.add_article_to_section(article)

    def create_new_section(self, height) -> None:
        if self.current_height == 0:
            beam_height = 0
        else:
            beam_height = 140

        if self.current_height + height + beam_height > self.height_limit:
            raise FailedHeightLimit

        self.current_section_key += 1
        self.current_section = Section(length=self.rack_length, height=height, beam=beam_height,
                                       x=self.x, y=self.y, space_above_emb=self.space_above_emb,
                                       space_inbetween_emb=self.space_inbetween_emb)
        self.sections[self.current_section_key] = self.current_section


class Section:
    def __init__(self, length, height, beam, x, y, space_above_emb, space_inbetween_emb):
        self.articlesNbr_assigned = set()
        self.emb_assigned = {}
        self.length_left = length
        self.height_left = height
        self.beam = beam
        self.section_x = x
        self.section_y = y
        self.emb_x = x
        self.emb_y = y
        self.space_above_emb = space_above_emb
        self.space_inbetween_emb = space_inbetween_emb

    def add_article_to_section(self, article) -> None:
        article_number = article.article_num
        emb = article.emb_type
        emb_length = article.length
        emb_height = article.emb_height

        self.emb_can_fit(emb_length, emb_height)  # Raises an custom error if it fails

        length_to_add = emb_length + self.space_inbetween_emb
        height_to_add = emb_height + self.space_above_emb
        self.length_left -= length_to_add
        self.height_left -= height_to_add

        self.articlesNbr_assigned.add(article_number)
        self.emb_assigned[emb] = {'x': self.emb_x,
                                  'y': self.emb_y,
                                  'length': emb_length,
                                  'height': emb_height}

        self.emb_x += length_to_add


    def emb_can_fit(self, emb_length: int, emb_height: int) -> None:
        if not emb_length + self.space_inbetween_emb > self.length_left:
            raise FailedSectionLength
        elif not emb_height + self.space_above_emb > self.height_left:
            raise FailedSectionHeight
