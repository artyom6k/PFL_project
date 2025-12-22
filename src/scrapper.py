# Не везде есть докстринги либо они неполные

import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

from telethon import TelegramClient  # Вы забыли закоммитить этот файл?


class TelegramScrapper:
    def __init__(self, config_path='config/config.yaml', channels_path='channels.txt'):
        self.base_dir = Path(__file__).resolve().parent.parent
        self.config_file = self.base_dir / config_path
        self.channels_file = self.base_dir / channels_path
        self._load_config()
        self._load_channels()
        self.start_date = datetime(2022, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
        self.end_date = datetime(2025, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
        self.client = TelegramClient('session_name', self.api_id, self.api_hash)

    def _load_config(self):
        """Загружает конфиг из config.yaml."""
        if not self.config_file.exists():
            raise FileNotFoundError(f"Конфигурационный файл не найден: {self.config_file}")

        with open(self.config_file, 'r', encoding='utf-8') as f:
            config = f.read()
            try:
                import yaml
                data = yaml.safe_load(config)
            except Exception as e:
                raise RuntimeError(f"Ошибка парсинга YAML: {e}")

        required = ['api_id', 'api_hash', 'phone']
        for key in required:
            if key not in data:
                raise KeyError(f"Отсутствует обязательное поле в config.yaml: {key}")

        self.api_id = data['api_id']
        self.api_hash = data['api_hash']
        self.phone = data['phone']

    def _load_channels(self):
        """Загружает список каналов из файла."""
        if not self.channels_file.exists():
            raise FileNotFoundError(f"Файл каналов не найден: {self.channels_file}")

        with open(self.channels_file, 'r', encoding='utf-8') as f:
            self.channels = [
                line.strip() for line in f
                if line.strip() and not line.strip().startswith('#')
            ]

        if not self.channels:
            raise ValueError("Список каналов пуст. Проверьте channels.txt")

    @staticmethod
    def _clean_channel_name(url: str) -> str:
        """Извлекает username из ссылки."""
        return url.rstrip('/').split('/')[-1]

    def _extract_erids(self, text: str) -> list:  # Method '_extract_erids' may be 'static'
        """Ищет erid=... с поддержкой URL-кодирования."""
        if not text:
            return []
        decoded = unquote(str(text))
        return re.findall(r'erid\s*=\s*[\w\d]+', decoded, re.IGNORECASE)

    async def _parse_channel(self, channel_url: str, txt_file: Path, idx: int):
        """Парсит один канал."""
        channel_name = self._clean_channel_name(channel_url)
        print(f"🚀 Парсинг канала {idx}: @{channel_name} (с {self.start_date.date()} по {self.end_date.date()})")

        count = 0
        start_time = time.time()
        messages_loaded = 0

        try:
            async for message in self.client.iter_messages(channel_name, offset_date=self.end_date, limit=None):
                messages_loaded += 1
                if not message.date:
                    continue

                if message.date > self.end_date:
                    continue

                if message.date < self.start_date:
                    print(f"⏹ Остановка: достигнута дата ранее {self.start_date.date()}")
                    break

                if not message.text:
                    continue

                text_str = str(message.text)
                found_erids = self._extract_erids(text_str)

                if message.entities:
                    for entity in message.entities:
                        if hasattr(entity, 'url') and entity.url:
                            found_erids.extend(self._extract_erids(entity.url))

                if found_erids:
                    count += 1
                    unique_erids = list(set(found_erids))

                    with open(txt_file, 'a', encoding='utf-8') as f:
                        f.write(f"=== Сообщение ID: {message.id} ===\n")
                        f.write(f"Дата: {message.date}\n")
                        f.write(f"Текст:\n{text_str}\n")
                        f.write("-" * 60 + "\n\n")

                    print(f"✅ Найдено erid в сообщении {message.id}: {unique_erids}")

            duration = time.time() - start_time
            print(f"✅ Канал @{channel_name} обработан. Найдено: {count} сообщений за {duration:.2f} сек.")
            print(f"📄 Результаты сохранены в: {txt_file}")

        except Exception as e:
            print(f"❌ Ошибка при парсинге канала @{channel_name}: {e}")

    async def run(self):
        """Запускает парсинг всех каналов."""
        print("🔑 Подключение к Telegram...")
        start_total = time.time()

        try:
            await self.client.start(self.phone)
            print("✅ Успешно вошёл!")
        except Exception as e:
            print(f"❌ Ошибка при подключении: {e}")
            return

        results_dir = self.base_dir / "results"
        results_dir.mkdir(exist_ok=True)  # создаёт, если не существует

        for idx, channel in enumerate(self.channels, start=1):
            channel_name = self._clean_channel_name(channel)
            txt_file = results_dir / f"{idx}_{channel_name}.txt"  # сохраняем в /results

            if txt_file.exists():
                txt_file.unlink()

            with open(txt_file, 'w', encoding='utf-8') as f:
                f.write(f"🚀 Результаты парсинга канала: @{channel_name}\n")
                f.write(f"Период: {self.start_date.date()} — {self.end_date.date()}\n")
                f.write("=" * 60 + "\n\n")

            await self._parse_channel(channel, txt_file, idx)

        total_duration = time.time() - start_total
        print(f"\n🎉 Все каналы успешно обработаны за {total_duration:.2f} сек. ({total_duration / 60:.2f} мин)")