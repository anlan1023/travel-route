import pandas as pd

df = pd.read_csv('data.csv')

df= df.drop_duplicates(subset=['景点ID'])

df['评分'] = df['评分'].fillna(0)
df['评论数量'] = df['评论数量'].fillna(0)

df['标签列表'] = df['标签列表'].str.replace('[', '',regex=False).str.replace(']', '',regex=False).str.replace("'",'',regex=False)


df.to_csv('clean.csv', index=False)