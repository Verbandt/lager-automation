class Article:
    def __init__(self, article_num, fill_rate, customer, emb_length, emb_width, emb_height, emb_needed, emb_type,
                 factory, common_part, brutto_weight):
        self.article_num = article_num
        self.fill_rate = fill_rate
        self.customer = customer
        self.emb_length = int(emb_length)
        self.emb_width = emb_width
        self.emb_height = emb_height
        self.emb_needed = int(emb_needed)
        self.emb_name = str(emb_type)
        self.emb_type = self.check_emb_type()
        self.factory = factory
        self.common_part = common_part
        self.brutto_weight = brutto_weight
        self.g_emb = True if emb_length in (1491, 1450) else False

        self.rotate_emb_if_needed()
        self.check_if_common_part()

        if self.emb_length > 3200 or self.emb_width > 3200:
            print(f"{self.article_num} har för stort emb")

    def check_emb_type(self):
        if 'b' in self.emb_name.lower():
            return 'plastic pallet'
        elif 'v' in self.emb_name.lower():
            return 'paper pallet'
        else:
            return 'wood pallet'

    def assign_project_name(self):
        projects_names = {
            '3': '03',
            '4': 'S/V/XC90',
            '5': 'XC90',
            '6': 'XC90 HEV',
            '9': 'S/V90',
            '11': 'V90',
            '14': 'SV90 HEV',
            '19': 'XC60',
            '20': 'XC60 HEV',
            '21': 'S/V60',
            '22': 'V60',
            '23': 'S/V60 HEV',
            '26': 'V216',
            '31': 'XC40',
            '32': 'XC40 BEV',
            '33': 'C40',
            '46': 'V436'
        }

        # return projects_names[self.product_code]

    def rotate_emb_if_needed(self):
        if self.emb_length > 1225 and self.emb_length not in (1450, 1491):
            self.emb_length, self.emb_width = self.emb_width, self.emb_length

    def check_if_common_part(self):
        if self.common_part == "Ja":
            self.factory = "Common"
