"""功能说明：携程景点列表抓取脚本，仅用于学习与研究。

运行前请配置以下环境变量（可写入项目根目录的 .env 文件）：

    CTRIP_COOKIE     浏览器开发者工具中复制的完整 Cookie 字符串，形如 "a=1; b=2"
    CTRIP_RMSTOKEN   head.extension 里 rmstoken 字段的值，可从请求载荷中复制
    CTRIP_CLIENT_ID  请求头 x-ctx-ubt-vid 对应的 cid，通常为一串数字

本脚本不内置任何账号凭据、设备标识与个人网络信息，请使用自己的账号并按目标站点
服务条款控制抓取频率。
"""
import csv
import os
import random
import time

import requests


# 通用请求头，不含任何个人标识。
BASE_HEADERS = {
    'accept': '*/*',
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'content-type': 'application/json',
    'cookieorigin': 'https://you.ctrip.com',
    'origin': 'https://you.ctrip.com',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'same-site',
    'user-agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    ),
}

COOKIE_RAW = os.getenv('CTRIP_COOKIE', '')
RMSTOKEN = os.getenv('CTRIP_RMSTOKEN', '')
CLIENT_ID = os.getenv('CTRIP_CLIENT_ID', '')


def parse_cookie(raw: str) -> dict:
    """功能说明：把 "a=1; b=2" 形式的 Cookie 字符串解析为字典。"""
    cookies = {}
    for pair in raw.split(';'):
        if '=' not in pair:
            continue
        key, value = pair.split('=', 1)
        cookies[key.strip()] = value.strip()
    return cookies


headers = dict(BASE_HEADERS)
if CLIENT_ID:
    headers['x-ctx-ubt-vid'] = CLIENT_ID

cookies = parse_cookie(COOKIE_RAW)

url = 'https://m.ctrip.com/restapi/soa2/18109/json/getAttractionList'
params = {}
if CLIENT_ID:
    params = {
        '_fxpcqlniredt': CLIENT_ID,
        'x-traceID': f'{CLIENT_ID}-0-0',
    }


def get_json(v, page):
    data = {
        "head": {
            "cid": CLIENT_ID,
            "ctok": "",
            "cver": "1.0",
            "lang": "01",
            "sid": "8888",
            "syscode": "999",
            "auth": "",
            "xsid": "",
            "extension": [
                {
                    "name": "rmstoken",
                    "value": RMSTOKEN
                }
            ]
        },
        "scene": "online",
        "districtId": v,
        "index": page,
        "sortType": 1,
        "count": 10,
        "filter": {
            "filterItems": []
        },
        "returnModuleType": "product"
    }
    response = requests.post(url, headers=headers, cookies=cookies, params=params, json=data).json()

    return response


def get_data_info(response):
    feeds = response.get('attractionList', [])

    csv_file = "data.csv"

    # 判断文件是否存在
    file_exists = os.path.isfile(csv_file)

    headers_row = ['景点ID', '所在区域', '景点名称', '评论数量', '评分', '是否广告', '是否推荐', '城市名称',
                   '图片链接', '距离市中心距离', '标签列表', '详情页链接', '市场票价', '优惠价格', '优惠描述',
                   '实际票价', '价格类型', '价格类型描述', '是否免费', '经度', '纬度', '热度评分']

    with open(csv_file, 'a', newline='', encoding='utf-8-sig') as csvfile:
        csvwriter = csv.writer(csvfile)
        if not file_exists:
            csvwriter.writerow(headers_row)
            print(f'已创建文件{csv_file}并写入表头')

        rows = []

        for feed in feeds:
            card = feed.get('card')
            coordinate = card.get('coordinate')

            poiId = card.get('poiId')  # 唯一标识
            title = card.get('zoneName')  # 景点名称
            region = card.get('poiName')  # 所在区域
            commentCount = card.get('commentCount')  # 评论数量
            commentScore = card.get('commentScore')  # 评分
            isAdvertisement = card.get('isAdvertisement')  # 是否为广告内容
            isRecommend = card.get('isRecommend')  # 是否被推荐
            districtName = card.get('districtName')  # 城市名称
            coverImageUrl = card.get('coverImageUrl')  # 封面图
            distancestr = card.get('distanceStr')  # 与市中心的距离
            tags_list = card.get('tagNameList', [])  # 标签
            detailUrl = card.get('detailUrl')  # 详情页链接
            marketPrice = card.get('marketPrice')  # 市场票价
            preferentialPrice = card.get('preferentialPrice')  # 优惠价格
            preferentialDesc = card.get('preferentialDesc')  # 优惠描述
            price = card.get('price', '免费')  # 实际票价
            priceType = card.get('priceType')  # 价格类型
            priceTypeDesc = card.get('priceTypeDesc')  # 价格类型描述
            isFree = card.get('isFree')  # 是否免费
            longitude = coordinate.get('longitude')  # 经度
            latitude = coordinate.get('latitude')  # 纬度
            heatScore = card.get('heatscore')  # 热度评分

            # 添加行到 rows 列表
            rows.append([poiId, title, region, commentCount, commentScore, isAdvertisement,
                         isRecommend, districtName, coverImageUrl, distancestr, tags_list,
                         detailUrl, marketPrice, preferentialPrice, preferentialDesc, price,
                         priceType, priceTypeDesc, isFree, longitude, latitude, heatScore])

        csvwriter.writerows(rows)


if __name__ == '__main__':
    if not COOKIE_RAW:
        raise SystemExit('未配置 CTRIP_COOKIE 环境变量，请参考文件头部说明后再运行。')

    city_dict = {
        '北京': 1,
        '广州': 152,
        '四川': 100009,
        '西藏': 100003,
        '大连': 4,
        '福州': 164,
        '云南': 100007,
    }
    for k, v in city_dict.items():
        for page in range(1, 30):
            response = get_json(v, page)
            get_data_info(response)
            print(f'{k}的第{page}页爬取完毕...')
            time.sleep(random.randint(1, 5))
