"""`webctl` command: parses args and forwards them to the daemon (starting it if needed)."""
import argparse
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import time
from importlib import resources

from . import HOME
from .daemon import STATE


