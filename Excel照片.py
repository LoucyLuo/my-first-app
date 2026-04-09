import os
import pandas as pd
from openpyxl import load_workbook
from pathlib import Path

EXCEL_FILE = r"D:\人工智能程序设计\作业\阳光服务部 失物汇总.xlsx"
SHEET_NAME = "汇总"
IMAGE_COL = 6  # G列
SAVE_DIR = r"D:\人工智能程序设计\作业\excel_images"

Path(SAVE_DIR).mkdir(exist_ok=True)
wb = load_workbook(EXCEL_FILE, data_only=True)
ws = wb[SHEET_NAME]

row_to_img = {}

for img in ws._images:
    row = img.anchor._from.row + 1
    col = img.anchor._from.col
    if col != IMAGE_COL:
        continue
    img_path = os.path.join(SAVE_DIR, f"item_{row}.jpg")
    with open(img_path, "wb") as f:
        f.write(img.ref)
    row_to_img[row] = img_path

df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET_NAME, header=1)
df["图片"] = df.index.map(lambda i: row_to_img.get(i + 3, ""))

NEW_EXCEL = r"D:\人工智能程序设计\作业\可导入_带图片路径.xlsx"
df.to_excel(NEW_EXCEL, index=False)

print("✅ 导出完成！")
print(f"📄 新Excel：{NEW_EXCEL}")
print("👉 直接导入APP.py即可显示图片！")