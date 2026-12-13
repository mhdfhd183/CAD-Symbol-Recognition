from rembg import remove
from PIL import Image

input_path = 'page_1.png'
output_path = 'output.png'

input = Image.open(input_path)
output = remove(input)
output.save(output_path)

# pip install rembg[gpu]

# downloads pretrained model, won't work for scanned documents