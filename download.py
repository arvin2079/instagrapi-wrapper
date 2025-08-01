from agents import agents


for agent in agents:
    agent.download_unread_videos_from_thread()