import pandas as pd
import comtypes.client as cc
import pythoncom
from pyautocad import Autocad, APoint

from article_class import Article
from racks import Racking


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
    def __init__(self, front_view):
        pythoncom.CoInitialize()
        self.bricscad = BricscadAutocad(create_if_not_exists=True, visible=True)  # NEW
        self.df: pd.DataFrame = self.import_and_clean_df()
        self.articles = self.create_articles()
        self.racking = {'VS': [], 'VV': [], 'Common': []}
        self.current_rack: Racking | None = None
        self.x_for_next_rack = 15000
        self.y_for_next_rack = 20000
        self.factories = {}
        self.factory_colors = {
            'VS': (255, 127, 159),
            'VV': (95, 76, 153),
            'Common': (61, 212, 36)
        }
        self.articles_tried_on_current_section = set()
        self.create_new_section = False
        self.created_a_new_racking = False

        self.emb_placed = 0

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
        for article in self.articles:
            if article.factory not in self.factories:
                self.factories[article.factory] = []
            self.factories[article.factory].append(article)

    def create_articles(self):
        articles = []

        for article, row in self.df.iterrows():
            articles.append(Article(
                article_num=row['ARTNR'],
                fill_rate=row['ANTALIEMB'],
                customer=row['LEVNR1'],
                emb_length=row['Längd'],
                emb_width=row['Bredd'],
                emb_height=row['Höjd'],
                emb_needed=row['Säkerthetslager + marginal'],
                emb_type=row['EMBTYP'],
                factory=row['Ovan Artikel Fabrik'],
                common_part=row['Common part']
            )
        )
        articles = sorted(articles, key=lambda a: (a.emb_height, a.emb_needed), reverse=True)
        return articles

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

    def create_new_racking(self, factory):
        color = self.factory_colors[factory]
        self.current_rack = Racking(self.x_for_next_rack, self.y_for_next_rack, color, factory)
        self.racking[factory].append(self.current_rack)

        self.x_for_next_rack += self.current_rack.rack_length

    def all_emb_placed(self, articles):
        for article in articles:
            if article.emb_needed > 0:
                return False
        return True

    def try_to_place_articles_in_section(self, articles):
        factory = articles[0].factory
        if not self.current_rack:
            self.create_new_racking(factory)

        for article in articles:
            if self.created_a_new_racking:
                self.created_a_new_racking = False
                break
            elif article.emb_needed <= 0:
                self.articles_tried_on_current_section.add(article.article_num)
                continue

            for emb in range(article.emb_needed):
                result = self.current_rack.try_to_add_article_to_racking(article,
                                                                         create_new_section=self.create_new_section)
                if result == "success":
                    self.articles_tried_on_current_section = set()
                    self.create_new_section = False
                    article.emb_needed -= 1
                    self.emb_placed += 1
                else:
                    # TODO: den försöker placera så många emb som behövs oavsett om artikeln har misslyckats
                    self.articles_tried_on_current_section.add(article.article_num)
                    if len(self.articles_tried_on_current_section) == len(articles):
                        self.articles_tried_on_current_section = set()
                        if self.create_new_section:
                            self.create_new_racking(article.factory)
                            self.created_a_new_racking = True
                        else:
                            self.create_new_section = True
                        break

    def add_articles_to_racking(self, articles):
        while not self.all_emb_placed(articles):
            self.try_to_place_articles_in_section(articles)
        self.articles_tried_on_current_section = set()
        self.current_rack = None

    def place_all_articles_in_racking(self):
        for factory, articles in self.factories.items():
            self.add_articles_to_racking(articles)
            self.x_for_next_rack = 10000
            self.y_for_next_rack += 20000

    def draw_racking_for_each_factory(self):
        for factory, racking in self.racking.items():
            self.draw_racking_from_front(racking, factory)
            self.draw_racking_from_top(racking, factory)


    def draw_racking_from_front(self, racking, factory):
        def draw_side_beams():
            self.draw_rect(rack.x, rack.y, 100, rack.current_height, rgb)
            self.draw_rect(rack.x + rack.rack_length, rack.y, 100, rack.current_height, rgb)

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
                    self.draw_rect(rack.x + 100, section.section_y, section.length, 140, rgb)

        rgb = self.factory_colors[factory]
        for rack in racking:
            draw_side_beams()
            draw_sections()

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
