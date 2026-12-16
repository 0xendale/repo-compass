import sys
from slug import slugify

if __name__ == "__main__":
    print(slugify(sys.argv[1]))
