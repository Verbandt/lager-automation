from overall_manager import Manager

manager = Manager()
manager.assign_articles_based_on_factory()
manager.place_all_articles_in_racking()
manager.draw_racking_for_each_factory()
manager.racks_cost.export_to_excel()

print(manager.emb_placed)
