from constants import AGENT_ACCOUNTS
from igwrapper import InstagramAgentWrapper


agents = [InstagramAgentWrapper(*list(item.values())) for item in AGENT_ACCOUNTS]

