# Read automatically by gunicorn on Render.
# Without threads, one student loading a video would hold up everyone else.
threads = 8
