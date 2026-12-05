"""Карточки уточнения боли в порядке откалиброванных целей AAC."""


# Название области и фразы от лица говорящего. Сторона не зависит от камеры.
REGIONS = {
    'Плечо': ('Болит плечо.', 'Болит левое плечо.', 'Болит правое плечо.'),
    'Рука': ('Болит рука.', 'Болит левая рука.', 'Болит правая рука.'),
    'Спина': ('Болит спина.',),
    'Нога': ('Болит нога.', 'Болит левая нога.', 'Болит правая нога.'),
    'Голова': ('Болит голова.',),
    'Живот': ('Болит живот.',),
}
AREA_PAGES = (('Плечо', 'Рука', 'Спина'), ('Нога', 'Голова', 'Живот'))
REQUESTS = ('Поправь подушку', 'Помоги повернуться', 'Побудь рядом', 'К ответам')
FEEDBACK = ('Ещё немного', 'Так хорошо', 'Другая просьба', 'Остановись')


class PainDialogue:
    def __init__(self):
        self.step = 'area'
        self.area_page = 0
        self.region = ''
        self.side = 0
        self.last_message = 'Мне больно.'

    @property
    def draft(self):
        return REGIONS[self.region][self.side] if self.region else 'Мне больно.'

    def controls(self):
        """Заголовок, две навигационные цели и четыре большие карточки."""
        if self.step == 'area':
            return ('Где болит?', 'В карточки', 'Другие области',
                    (*AREA_PAGES[self.area_page], 'Без уточнения'))
        if self.step == 'side':
            return ('С какой стороны?', 'К областям', 'В карточки',
                    ('Моё левое', 'Моё правое', 'Без стороны', 'К областям'))
        if self.step == 'review':
            return ('Проверить фразу', 'Назад', 'В карточки',
                    ('Сказать', 'Исправить', 'Без уточнения', 'К областям'))
        if self.step == 'request':
            return 'Чем помочь?', 'К областям', 'В карточки', REQUESTS
        return 'Как сейчас?', 'К просьбам', 'В карточки', FEEDBACK

    def choose(self, index):
        """Вернуть только фразу, которую пользователь попросил произнести."""
        if self.step == 'area':
            if index == 3:
                self.step = 'request'
            else:
                self.region = AREA_PAGES[self.area_page][index]
                self.side = 0
                self.step = 'side' if len(REGIONS[self.region]) > 1 else 'review'
        elif self.step == 'side':
            if index == 3:
                self.step = 'area'
            else:
                self.side = (1, 2, 0)[index]
                self.step = 'review'
        elif self.step == 'review':
            if index == 0:
                self.step = 'request'
                return self.draft
            if index == 1:
                self.back()
            else:
                self.step = 'request' if index == 2 else 'area'
        elif self.step == 'request':
            self.step = 'feedback'
            if index < 3:
                return REQUESTS[index] + '.'
        elif index == 2:
            self.step = 'request'
        else:
            return FEEDBACK[index] + '.'
        return None

    def back(self):
        if self.step == 'review' and len(REGIONS[self.region]) > 1:
            self.step = 'side'
        elif self.step == 'feedback':
            self.step = 'request'
        else:
            self.step = 'area'
