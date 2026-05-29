from rss_feed.parsers.moneycontrol import MoneyControlParser
from rss_feed.parsers.registry import register

register('moneycontrol.com', MoneyControlParser())
