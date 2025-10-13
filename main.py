from overall_manager import Manager

manager = Manager(front_view=True)
manager.assign_articles_based_on_factory()
manager.place_all_articles_in_racking()
manager.draw_racking_for_each_factory()
print(manager.emb_placed)