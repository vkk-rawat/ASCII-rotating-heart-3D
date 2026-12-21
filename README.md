# ASCII rotating heart 3D

A solid, lit 3D heart that spins in your terminal, drawn with ASCII characters. It's a riff on the famous [donut.c](https://www.a1k0n.net/2011/07/20/donut-math.html).

**Live demo:** https://vkk-rawat.github.io/ASCII-rotating-heart-3D/

```
    #$$##**!
 @@@@$$###**!!!;   $@$$*!=;:
@@$$$$##****!!!!=;~@@**!=;;:~-
$$$$###***!!!!!!===;@@!;;::~~-,
#$$##*****!!!======;;;;;::~~-,,.
##*****!!!!!======;;;;::~~--,...
;!!*!!!!========;;;;;;~~~--,,...
 :============;;;;;;;=:--,,.....
   ::;;;;;==;;;;;;====:,,,.....
    ,~::;;;;;;;;;;====,,......
       ,~:::;;;;;=====~.....
         ,-~::;;;======....
           .-~:;;======..
              ,~:;====..
                -~;===.
                  :;..
```

## Run it in your terminal

You need Python 3.9 or newer and numpy. It runs on Windows, macOS and Linux.

```
git clone https://github.com/vkk-rawat/ASCII-rotating-heart-3D.git
cd ASCII-rotating-heart-3D
pip install numpy
python main.py
```

On Windows, if `python` isn't recognised, use the `py` launcher instead: `py -m pip install numpy`, then `py main.py`.

## Controls

| Key | Action |
|---|---|
| `a` / `d` | Spin slower / faster about the X axis |
| `w` / `s` | Spin faster / slower about the Y axis |
| `q` or `Ctrl+C` | Quit |

The heart scales to fit your terminal window and follows it when you resize. The browser version takes the same spin keys; its code is in [`docs/`](docs/).
