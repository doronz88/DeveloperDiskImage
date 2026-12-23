import os
import plistlib

import pytest

from developer_disk_image.exceptions import DeveloperDiskImageException, GithubRateLimitExceededError
from developer_disk_image.repo import DEFAULT_REF, DeveloperDiskImageRepository

PLATFORMS = ('iOS', 'tvOS', 'watchOS', 'xrOS')


def repository() -> DeveloperDiskImageRepository:
    """Read the revision under test, so a pull request is checked against its own payloads.

    Reading `main` unconditionally would mean a pull request that publishes new files could never
    see them, and would only go green after being merged.
    """
    return DeveloperDiskImageRepository.create(
        github_token=os.getenv('GITHUB_TOKEN'), ref=os.getenv('GITHUB_SHA') or DEFAULT_REF)


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
def test_developer_disk_image():
    repo = repository()
    assert repo.get_developer_disk_image('16.4') is not None
    assert repo.get_developer_disk_image('16.4aaaa') is None


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
@pytest.mark.parametrize('platform', PLATFORMS)
def test_personalized_disk_image(platform):
    personalized = repository().get_personalized_disk_image(platform)
    identities = plistlib.loads(personalized.build_manifest)['BuildIdentities']
    assert any('PersonalizedDMG' in identity['Manifest'] for identity in identities)
    assert personalized.image and personalized.trustcache


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
def test_unpublished_platform():
    with pytest.raises(DeveloperDiskImageException, match='Xcode_beOS_DDI_Cryptex'):
        repository().get_cryptex_disk_image('beOS')


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
def test_every_platform_is_of_the_same_build():
    """One `ddi-<build>` tag covers every platform, so none may be left behind by an update."""
    repo = repository()
    builds = {platform: plistlib.loads(repo.get_cryptex_disk_image(platform).build_manifest)['ProductBuildVersion']
              for platform in PLATFORMS}
    assert len(set(builds.values())) == 1, builds


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
@pytest.mark.parametrize('platform', PLATFORMS)
def test_cryptex_disk_image(platform):
    cryptex_disk_image = repository().get_cryptex_disk_image(platform)
    info = plistlib.loads(cryptex_disk_image.cryptex_info)
    # watchOS names its cryptex differently from every other platform
    expected = 'com.apple.dt.developer-cryptex' if platform == 'watchOS' else 'com.apple.MobileAsset.DDI'
    assert info['CFBundleIdentifier'] == expected
    assert info['RequiredMountPath'] == '/System/Developer'
    assert cryptex_disk_image.image and cryptex_disk_image.trustcache and cryptex_disk_image.root_hash


@pytest.mark.xfail(raises=GithubRateLimitExceededError)
def test_cryptex_build_manifest_declares_the_published_names():
    """The published manifest must describe the published layout, or a downloaded copy is unusable."""
    cryptex_disk_image = repository().get_cryptex_disk_image()
    identity = next(identity for identity in plistlib.loads(cryptex_disk_image.build_manifest)['BuildIdentities']
                    if 'Cryptex1,GenericDmg' in identity['Manifest'])
    assert identity['Manifest']['Cryptex1,GenericDmg']['Info']['Path'] == 'Image.dmg'
    assert identity['Manifest']['Cryptex1,CryptexInfoPlist']['Info']['Path'] == 'Image.dmg.cryptex_info'
