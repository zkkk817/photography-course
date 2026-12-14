"""Official award archive boundaries for the sixteen editorial groups."""
from dataclasses import dataclass
import re

from source_quality import public_url


@dataclass(frozen=True)
class AwardSource:
    name: str
    name_zh: str
    archive: str
    official_pages: dict[str, str]
    first_year: int = 2022
    priority: str = "P1"

    def accepts(self, url: str) -> bool:
        page = public_url(url)
        path = self.official_pages.get(page.hostname.removeprefix("www."))
        return bool(path and re.fullmatch(path, page.path))


AWARD_SOURCES = {
    "pulitzer": AwardSource("Pulitzer Prize", "普利策摄影奖", "https://www.pulitzer.org/prize-winners-by-category/216",
                            {"pulitzer.org": r"/(?:winners|finalists)/[^/]+/?",
                             "ap.org": r"/the-definitive-source/announcements/aps-20\d{2}-pulitzer-prize-winning-photos/?"}, 2016),
    "wpp": AwardSource("World Press Photo", "世界新闻摄影大赛（荷赛）", "https://www.worldpressphoto.org/collection/photo-contest",
                       {"worldpressphoto.org": r"/collection/photo-contest/20\d{2}/[^/]+/\d+/?"},
                       2016),
    "poyi": AwardSource("Pictures of the Year International", "年度图片奖（POYi）", "https://poy.org/pastcompetitions.html",
                        {"poy.org": r"/\d{2,3}/.+", "archive.poy.org": r"/.+", "poyi.org": r"/.+",
                         "rjionline.org": r"/.+", "journalism.missouri.edu": r"/.+"}),
    "smith": AwardSource("W. Eugene Smith Grant", "尤金·史密斯人道主义摄影奖", "https://www.smithfund.org/recipients-1",
                         {"smithfund.org": r"/(?:20\d{2}[^/]+|grant-recipients)/?"}),
    "swpa": AwardSource("Sony World Photography Awards", "索尼世界摄影奖", "https://www.worldphoto.org/sony-world-photography-awards/winners-galleries",
                        {"worldphoto.org": r"/sony-world-photography-awards/winners-galleries/20\d{2}/.+"}, 2016),
    "ipa": AwardSource("International Photography Awards", "IPA 国际摄影奖", "https://www.photoawards.com/winner/",
                       {"photoawards.com": r"/winner/(?:zoom\.php|.+)"}),
    "lensculture": AwardSource("LensCulture Awards", "LensCulture 摄影奖",
                               "https://www.lensculture.com/explore/award-winners",
                               {host: r"/(?:photo-competitions/.+/winners|explore/award-winners/.+|[^/]+/articles/.+)"
                                for host in ("lensculture.com", "p7.lensculture.com", "p8.lensculture.com")}),
    "loba": AwardSource("Leica Oskar Barnack Award", "徕卡奥斯卡·巴纳克摄影奖",
                        "https://www.leica-oskar-barnack-award.com/en/winners.html",
                        {"leica-oskar-barnack-award.com": r"/en/winners/[^/]+\.html"}, 2016),
    "taylor-wessing": AwardSource("Taylor Wessing Photo Portrait Prize", "Taylor Wessing 肖像摄影奖",
                                 "https://www.npg.org.uk/whatson/exhibitions/2024/taylor-wessing-photo-portrait-prize-2024/",
                                 {"npg.org.uk": r"/(?:whatson/exhibitions/20\d{2}/taylor-wessing[^/]*|about/press/[^/]*taylor-wessing[^/]*)(?:/.*)?"}),
    "aap": AwardSource("All About Photo / Monochrome", "All About Photo／单色摄影奖",
                       "https://www.all-about-photo.com/photography-awards/",
                       {"all-about-photo.com": r"/all-about-photo-contest/\d+/[^/]+/?",
                        "monoawards.com": r"/winners-gallery/.+"}),
    "wpy": AwardSource("Wildlife Photographer of the Year", "年度野生动物摄影师",
                       "https://www.nhm.ac.uk/wpy/gallery",
                       {"nhm.ac.uk": r"/(?:wpy/gallery/20\d{2}-[^/]+|discover/news/20\d{2}/[^/]+/wildlife-photographer-of-the-year[^/]+|press-office/Wildlife-Photographer-of-the-Year/[^/]+)/?"}),
    "natgeo": AwardSource("National Geographic Photo Contest", "国家地理摄影大赛",
                          "https://www.nationalgeographic.com/contests/",
                          {"nationalgeographic.com": r"/(?:photography/article/[^/]+|Oursgheritage)/?",
                           "assets-cdn.nationalgeographic.com": r"/natgeo/static/newsletters/[^/]+/photography\.html"}),
    "siena": AwardSource("Siena / Drone Photo Awards", "锡耶纳／无人机摄影奖", "https://www.sienawards.com/en/drone",
                         {"droneawards.photo": r"/gallery/photo/\d+/?", "sienawards.com": r"/en/.+"}),
    "huasai": AwardSource("China International Press Photo / Golden Lens", "华赛／金镜头",
                          "https://pic.people.com.cn/n1/2026/0603/c415374-40733353.html",
                          {"pic.people.com.cn": r"/n\d+/.+\.html", "xinhuanet.com": r"/.+\.htm[l]?",
                           "news.hndaily.cn": r"/h5/html5/20\d{2}-.+/content_\d+_\d+\.htm",
                           "sxllnews.cn": r"/20\d{2}-.+/\d+_\d+\.html",
                           "cnphotos.net": r"/.+"}, priority="P2"),
    "cpa": AwardSource("National Photography Art Exhibition / Photography Festivals", "国展／丽水·平遥·大理摄影节",
                       "https://www.cpanet.org.cn/detail_news_141901.html",
                       {"cpanet.org.cn": r"/detail_(?:news|picdetail)_\d+\.html",
                        "xmwenlian.com": r"/home/article/detail/id/\d+\.html",
                        "news.hndaily.cn": r"/h5/html5/20\d{2}-.+/content_\d+_\d+\.htm"}, priority="P2"),
    "xmage": AwardSource("HUAWEI XMAGE / Xiaomi Leica", "华为 XMAGE／小米徕卡",
                         "https://consumer.huawei.com/en/campaign/xmage/winnerslist/2024/",
                         {"consumer.huawei.com": r"/(?:en|cn)/campaign/xmage/winnerslist/20\d{2}/?",
                          "mi.com": r"/.*(?:photography|leica|imaging).+"}, priority="P2"),
}
