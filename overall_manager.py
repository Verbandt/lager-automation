import pprint

import pandas as pd
import comtypes.client as cc
import pythoncom
from pyautocad import Autocad, APoint
from collections import defaultdict

from article_class import Article
from racks import Section
from cost_manager import RacksCost


class BricscadAutocad(Autocad):
    PROGID = "BricscadApp.AcadApplication"  # attach to BricsCAD, not AutoCAD

    @property
    def app(self):
        if self._app is None:
            try:
                self._app = cc.GetActiveObject(self.PROGID, dynamic=True)
            except OSError:
                if not self._create_if_not_exists:
                    raise
                self._app = cc.CreateObject(self.PROGID, dynamic=True)
                self._app.Visible = self._visible
        return self._app

    @property
    def doc(self):
        app = self.app
        try:
            return app.ActiveDocument
        except Exception:
            return app.Documents.Add()

    @property
    def model(self):
        return self.doc.ModelSpace


class Manager:
    def __init__(self):
        pythoncom.CoInitialize()
        self.bricscad = BricscadAutocad(create_if_not_exists=True, visible=True)  # NEW
        self.racks_cost = RacksCost()

        self.racking = {'VS': [], 'VV': [], 'Common': []}
        self.current_section: Section | None = None
        self.x_for_next_section = 15000
        self.y_for_next_section = 20000
        self.factories = defaultdict(lambda: defaultdict(list))
        self.factory_colors = {
            'VS': (255, 127, 159),
            'VV': (95, 76, 153),
            'Common': (61, 212, 36)
        }
        self.articles_tried_on_current_section = set()
        self.create_new_shelf = False
        self.created_a_new_section = False

        self.emb_placed = 0
        self.emb_type_counter = defaultdict(lambda: defaultdict(int))

        self.df: pd.DataFrame = self.import_and_clean_df()
        self.normal_articles, self.g_emb_articles = self.create_articles()
        # self.g_emb_articles = []  # Ta väck senare
        self.all_articles = {'normal': self.normal_articles,
                             'g_emb': self.g_emb_articles}

    def count_emb_type(self, emb_type, emb_needed, factory, common_part) -> None:
        factory = 'Common part' if common_part == "Ja" else factory
        self.emb_type_counter[factory][emb_type] += emb_needed

    def import_and_clean_df(self) -> pd.DataFrame:
        df = pd.read_excel(r'C:\Users\KMOLLER2\OneDrive - Volvo Cars\Desktop\Johannes hatar HF\Köpart nya.xlsx',
                           sheet_name='Köpartiklar')
        df = df.applymap(
            lambda x: " ".join(str(x).split()) if isinstance(x, str) else x
        )

        col = "Säkerthetslager + marginal"
        df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df[df[col].notna() & (df[col] != 0)]
        df.reset_index(drop=True, inplace=True)

        col = "Ovan Artikel Fabrik"
        df[col] = df[col].replace("", pd.NA)
        df = df.dropna(subset=[col])

        return df

    def assign_articles_based_on_factory(self):
        for article_list, articles in self.all_articles.items():
            for article in articles:
                self.factories[article.factory][article_list].append(article)

    def create_articles(self) -> tuple[list[Article], list[Article]]:
        all_articles = []

        for article, row in self.df.iterrows():
            all_articles.append(Article(
                article_num=row['ARTNR'],
                fill_rate=row['ANTALIEMB'],
                customer=row['LEVNR1'],
                emb_length=row['Längd'],
                emb_width=row['Bredd'],
                emb_height=row['Höjd'],
                emb_needed=row['Säkerthetslager + marginal'],
                emb_type=row['EMBTYP'],
                factory=row['Ovan Artikel Fabrik'],
                common_part=row['Common part'],
                brutto_weight=row['Emb brutto vikt']
            )
            )

        all_articles = sorted(all_articles, key=lambda a: (a.emb_height, a.emb_needed), reverse=True)
        g_emb_articles = [a for a in all_articles if a.emb_length in (1491, 1450)]
        normal_articles = [a for a in all_articles if a.emb_length not in (1491, 1450)]

        return normal_articles, g_emb_articles

    def add_text_in_rect(self, article_num, emb, project_name, text_point, width):
        article_num = str(article_num)
        emb = str(emb)

        text_height = width * 0.1
        text_height2 = width * 0.1
        text_height3 = width * 0.1
        second_line_point = APoint(text_point.x, text_point.y - text_height2 - 130)
        third_line_point = APoint(second_line_point.x, second_line_point.y - 180)

        self.bricscad.model.AddText(article_num, text_point, text_height)
        self.bricscad.model.AddText(emb, second_line_point, text_height2)
        self.bricscad.model.AddText(project_name, third_line_point, text_height3)

    def add_text_in_rack(self, article_num, text_point, text_height):
        article_num = str(article_num)

        self.bricscad.model.AddText(article_num, text_point, text_height)

    def set_truecolor(self, line, r, g, b):
        # Get the TrueColor object
        color = self.bricscad.app.GetInterfaceObject("BricscadDb.AcadAcCmColor")

        # Set the RGB color
        color.SetRGB(r, g, b)

        # Apply the color to the line
        line.TrueColor = color

    def create_new_section(self, factory, article_type):
        if factory == "VS":
            rack_type = "medium_frame_6m"
            double_frames = False
            type_of_beam = "beam_3600"
        else:
            rack_type = "heavy_frame_5m"
            double_frames = True
            type_of_beam = "beam_1900"

        color = self.factory_colors[factory]
        self.current_section = Section(self.x_for_next_section, self.y_for_next_section, color, factory,
                                       self.racks_cost, article_type, type_of_beam=type_of_beam)
        self.racking[factory].append(self.current_section)
        self.x_for_next_section += self.current_section.rack_length

        self.racks_cost.add_a_new_section(back_cover=False, type_of_frame=rack_type, double_frames=double_frames)

    def all_emb_placed(self, articles):
        for article in articles:
            if article.emb_needed > 0:
                return False
        return True

    def try_to_place_articles_in_section(self, articles, article_type):
        factory = articles[0].factory
        if not self.current_section:
            self.create_new_section(factory, article_type)

        for article in articles:
            if self.created_a_new_section:
                self.created_a_new_section = False
                break
            elif article.emb_needed <= 0:
                self.articles_tried_on_current_section.add(article.article_num)
                continue

            for emb in range(article.emb_needed):
                result = self.current_section.try_to_add_article_to_section(article,
                                                                            create_new_section=self.create_new_shelf)
                if result == "success":
                    self.articles_tried_on_current_section = set()
                    self.create_new_shelf = False
                    article.emb_needed -= 1
                    self.emb_placed += 1
                else:
                    # TODO: den försöker placera så många emb som behövs oavsett om artikeln har misslyckats
                    self.articles_tried_on_current_section.add(article.article_num)
                    if len(self.articles_tried_on_current_section) == len(articles):
                        self.articles_tried_on_current_section = set()
                        if self.create_new_shelf:
                            self.create_new_section(article.factory, article_type)
                            self.created_a_new_section = True
                        else:
                            self.create_new_shelf = True
                        break

    def add_articles_to_racking(self, articles, article_type):
        while not self.all_emb_placed(articles):
            self.try_to_place_articles_in_section(articles, article_type)
        self.articles_tried_on_current_section = set()
        self.current_section = None

    def place_all_articles_in_racking(self):
        for factory, article_list in self.factories.items():
            for article_type, articles in article_list.items():
                self.add_articles_to_racking(articles, article_type)
            self.x_for_next_section = 10000
            self.y_for_next_section += 20000

    def draw_racking_for_each_factory(self):
        for factory, racking in self.racking.items():
            self.draw_racking_from_front(racking, factory)
            self.draw_racking_from_top(racking, factory)

    def draw_racking_from_front(self, racking, factory):
        def draw_side_beams():
            self.draw_rect(rack.x, rack.y, 90, rack.current_height, rgb)
            self.draw_rect(rack.x + rack.rack_length, rack.y, 90, rack.current_height, rgb)

        def draw_emb(embs):
            for emb in embs:
                self.draw_rect(emb.x, emb.y, emb.length, emb.height, emb.emb_color)
                center_y = emb.y + emb.height / 1.2
                text_point = APoint(emb.x + 20, center_y)
                self.add_text_in_rect(emb.article_num, emb.name, "", text_point, emb.length)

        def draw_sections():
            for section in rack.sections:
                draw_emb(section.emb_assigned)

                if section.beam != 0:
                    # Draws the beam
                    self.draw_rect(rack.x + 90, section.section_y, section.length, rack.beam_height, rgb)

        def draw_rack_weight():
            text_point = APoint(rack.x + 1000, rack.y - 1000)
            self.add_text_in_rect(f"{round(rack.weight)}kg", "", "", text_point, rack.rack_length)

        rgb = self.factory_colors[factory]
        for rack in racking:
            draw_side_beams()
            draw_sections()
            draw_rack_weight()

    def draw_racking_from_top(self, racking, factory):

        def find_highest_rack_in_factory() -> int:
            l_racking = self.racking[factory]
            max_height = 0

            for l_rack in l_racking:
                if l_rack.current_height > max_height:
                    max_height = l_rack.current_height

            return max_height

        def draw_rack_outline():
            self.draw_rect(rack.x, rack.y + height_for_top_view, rack.rack_length, rack.rack_width, rgb)

        rgb = self.factory_colors[factory]
        height_for_top_view = find_highest_rack_in_factory() + 5000
        for rack in racking:
            draw_rack_outline()

    def draw_rect(self, base_x: float, base_y: float, width: float, height: float, rgb: tuple[int, int, int]):
        bl = APoint(base_x, base_y)
        br = APoint(base_x + width, base_y)
        tr = APoint(base_x + width, base_y + height)
        tl = APoint(base_x, base_y + height)

        r, g, b = rgb

        for p1, p2 in [(bl, br), (br, tr), (tr, tl), (tl, bl)]:
            line = self.bricscad.model.AddLine(p1, p2)
            self.set_truecolor(line, r, g, b)
