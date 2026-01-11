.PHONY: test help

.DEFAULT_GOAL = help

## Run tests
test:
	DJANGO_SETTINGS_MODULE=test_settings python -m pytest -v

help:
	@echo "Please use \`make <target>' where <target> is one of:"
	@echo
	@awk '/^[a-zA-Z\-0-9_]+:/ { \
		helpMessage = match(lastLine, /^## (.*)/); \
		if (helpMessage) { \
			helpCommand = substr($$1, 0, index($$1, ":")-1); \
			helpMessage = substr(lastLine, RSTART + 3, RLENGTH); \
			printf "%-30s %s\n", helpCommand, helpMessage; \
		} \
	} \
	{ lastLine = $$0 }' $(MAKEFILE_LIST)
