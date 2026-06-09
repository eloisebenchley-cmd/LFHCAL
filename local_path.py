import json


with open("/home/lfhcal24/package/master_doc.json", "r") as f:
    constants = json.load(f)


def get_local_path():

    return constants["home path"]
def get_images_path(title):
    date = title.split("_")[0]
    run_num = title.split("n")[1]
    path = get_local_path()
    return f"{path}images/{title}"