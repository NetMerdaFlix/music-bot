"""
Módulo responsável por toda a lógica de download via Deemix
"""

import logging
from pathlib import Path
from typing import Optional

from deezer import Deezer
from deemix import generateDownloadObject
from deemix.downloader import Downloader
from deemix.settings import load as load_settings

logger = logging.getLogger(__name__)


class MusicDownloader:
    """
    Gerencia a sessão Deezer e realiza os downloads via Deemix.
    """

    def __init__(self, arl_token: str, download_path: Path):
        self.arl_token    = arl_token
        self.download_path = download_path
        self.dz           = Deezer()
        self._logged_in   = False

        self.download_path.mkdir(parents=True, exist_ok=True)

    # ── Autenticação ──────────────────────────────────────────────

    def login(self) -> bool:
        """Autentica na API do Deezer via token ARL."""
        if not self.arl_token:
            logger.warning("Token ARL não fornecido.")
            return False
        try:
            self._logged_in = self.dz.login_via_arl(self.arl_token)
            if self._logged_in:
                logger.info("✅ Login no Deezer realizado com sucesso.")
            else:
                logger.error("❌ Falha no login. Verifique seu token ARL.")
            return self._logged_in
        except Exception as exc:
            logger.error(f"Erro ao fazer login: {exc}")
            return False

    @property
    def logged_in(self) -> bool:
        return self._logged_in

    # ── Informações ───────────────────────────────────────────────

    def get_track_info(self, track_id: str) -> dict:
        track = self.dz.api.get_track(track_id)
        return {
            "title":    track["title"],
            "artist":   track["artist"]["name"],
            "album":    track.get("album", {}).get("title", "N/A"),
            "duration": track.get("duration", 0),
            "cover":    track.get("album", {}).get("cover_big", ""),
        }

    def get_album_info(self, album_id: str) -> dict:
        album = self.dz.api.get_album(album_id)
        return {
            "title":        album["title"],
            "artist":       album["artist"]["name"],
            "nb_tracks":    album.get("nb_tracks", 0),
            "release_date": album.get("release_date", "N/A"),
            "cover":        album.get("cover_big", ""),
            "genre":        album.get("genres", {}).get("data", [{}])[0].get("name", "N/A"),
        }

    def get_playlist_info(self, playlist_id: str) -> dict:
        pl = self.dz.api.get_playlist(playlist_id)
        return {
            "title":     pl["title"],
            "creator":   pl.get("creator", {}).get("name", "N/A"),
            "nb_tracks": pl.get("nb_tracks", 0),
            "duration":  pl.get("duration", 0),
            "cover":     pl.get("picture_big", ""),
        }

    def get_artist_info(self, artist_id: str) -> dict:
        artist = self.dz.api.get_artist(artist_id)
        return {
            "name":     artist["name"],
            "nb_fan":   artist.get("nb_fan", 0),
            "nb_album": artist.get("nb_album", 0),
            "picture":  artist.get("picture_big", ""),
        }

    def get_genre_info(self, genre_id: str) -> dict:
        """Retorna informações do gênero e seus top artistas."""
        genre   = self.dz.api.get_genre(genre_id)
        artists = self.dz.api.get_genre_artists(genre_id)
        radios  = self.dz.api.get_genre_radios(genre_id)

        return {
            "name":    genre.get("name", "Gênero"),
            "picture": genre.get("picture_big", ""),
            "artists": artists.get("data", [])[:8],
            "radios":  radios.get("data", [])[:5],
        }

    def search_tracks(self, query: str, limit: int = 6) -> list[dict]:
        """Busca músicas na API do Deezer."""
        results = self.dz.api.search(query, limit=limit)
        tracks = []
        for t in results.get("data", []):
            tracks.append({
                "id":       t["id"],
                "title":    t["title"],
                "artist":   t["artist"]["name"],
                "album":    t.get("album", {}).get("title", ""),
                "duration": t.get("duration", 0),
            })
        return tracks

    # ── Download ──────────────────────────────────────────────────

    def download(
        self,
        url: str,
        bitrate: str,
        progress_callback=None,
    ) -> tuple[int, int]:
        """
        Realiza o download de uma URL do Deezer.

        Retorna (sucesso, total).
        """
        if not self._logged_in:
            raise RuntimeError("Bot não autenticado no Deezer.")

        dl_settings = load_settings(str(self.download_path))
        dl_settings["downloadLocation"] = str(self.download_path)
        dl_settings["maxBitrate"]       = bitrate
        dl_settings["overwriteFile"]    = "n"
        dl_settings["createPlaylistFolder"] = True
        dl_settings["createArtistFolder"]   = True
        dl_settings["createAlbumFolder"]    = True

        download_objects = generateDownloadObject(self.dz, url, bitrate)

        if not isinstance(download_objects, list):
            download_objects = [download_objects]

        total, success = len(download_objects), 0

        for i, obj in enumerate(download_objects, 1):
            try:
                if progress_callback:
                    progress_callback(i, total)

                downloader = Downloader(self.dz, obj, dl_settings)
                downloader.start()
                success += 1
                logger.info(f"✅ Download {i}/{total} concluído.")
            except Exception as exc:
                logger.error(f"❌ Erro no item {i}/{total}: {exc}")

        return success, total
