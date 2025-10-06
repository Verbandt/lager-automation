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
        self.articles_for_racking = {'VS': [], 'VV': []}
        self.racking = {'VS': [], 'VV': []}
        self.current_rack: Racking = Racking(x=10000, y=10000)
        self.x_for_next_rack = 10000 + self.current_rack.rack_length
        self.y_for_next_rack = 10000 + self.current_rack.rack_width
        self.factories = {}
        self.factory_colors = {
            'VS': (255, 127, 159),
            'VV': (95, 76, 153),
        }
        self.articles_tried_on_current_section = set()


    def import_and_clean_df(self) -> pd.DataFrame:
        df = pd.read_excel(r'C:\Users\KMOLLER2\OneDrive - Volvo Cars\Desktop\Johannes hatar HF\Köpart nya.xlsx',
                           sheet_name='Blad1')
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
                factory=row['Ovan Artikel Fabrik']
            )
            )
        articles = sorted(articles, key=lambda a: (a.emb_height, a.emb_needed), reverse=True)
        return articles

    def add_text_in_rect(self, article_num, emb, project_name, text_point, width):
        article_num = str(article_num)
        emb = str(emb)

        text_height = width * 0.15
        text_height2 = width * 0.2
        text_height3 = width * 0.1
        second_line_point = APoint(text_point.section_x, text_point.y - text_height2 - 130)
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

    def create_new_racking(self):
        self.current_rack = Racking(self.x_for_next_rack, self.y_for_next_rack)
        self.x_for_next_rack += self.current_rack.rack_length
        self.y_for_next_rack += self.current_rack.rack_width

    def all_emb_placed(self):
        for article in self.articles:
            if article.emb_needed > 0:
                return False
        return True

    def try_to_place_articles_in_section(self, articles):
        for article in articles:
            if article.emb_needed <= 0:
                continue

            result = self.current_rack.try_to_add_article_to_racking(article)
            if result == "succes":
                self.articles_tried_on_current_section = set()
                article.emb_needed -= 1
            else:
                self.articles_tried_on_current_section.add(article.article_num)
                if len(self.articles_tried_on_current_section) == self.articles:
                    self.create_new_racking()
                    self.articles_tried_on_current_section = set()
                    break

    def add_articles_to_racking(self, articles):
        while not self.all_emb_placed():
            self.try_to_place_articles_in_section(articles)

    def place_all_articles_in_racking(self):
        for factory, articles in self.factories.items():
            self.add_articles_to_racking(articles)

    def draw_racking_for_each_factory(self):
        for factory, racking in self.racking.items():
            self.draw_racking_from_front(racking)

    def draw_racking_from_front(self, racking):
        for rack in racking:


